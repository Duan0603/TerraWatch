"""Audit/normalize new polygon inventories, never infer negatives from GIS codes.
Raw sources are read-only; suspect rings/invalid geometries are not silently fixed.
Normalized GeoJSON uses WGS84; metric comparisons use a declared UTM48N CRS.
"""
import csv
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
import shapefile
import shapely
from shapely.geometry.polygon import orient
from rasterio.crs import CRS
from rasterio.warp import transform

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT/'data/raw/search_candidates/11095611/extracted'
OUT = ROOT/'data/processed/polygon_audit'
EVENTS = {'Ketsana':(2009,8744,32648),'Podul':(2013,915,32649),'Molave':(2020,10257,32648)}
SOURCE_URL = 'https://doi.org/10.5281/zenodo.11095611'


def reproject(geometry, source, target):
    def coordinates(xy):
        x,y = transform(source,target,xy[:,0].tolist(),xy[:,1].tolist())
        return np.column_stack([x,y])
    return shapely.transform(geometry, coordinates)


def polygon_from_shape(shape):
    """Use shapefile ring semantics; reject ambiguous organization, do not repair."""
    errors = {}
    if shape.shapeType not in {shapefile.POLYGON,shapefile.POLYGONM,shapefile.POLYGONZ}:
        return None, {'unexpected_shape_type':shape.shapeType}
    starts = list(shape.parts)+[len(shape.points)]
    rings = [list(shape.points[a:b]) for a,b in zip(starts,starts[1:])]
    if not rings:
        return None, {'empty_geometry':1}
    if any(len(r)<4 or r[0]!=r[-1] for r in rings):
        return None, {'unclosed_or_short_ring':1}
    polygons = shapefile.organize_polygon_rings(rings,return_errors=errors)
    if errors:
        return None, errors
    geometries = [shapely.Polygon(p[0],p[1:]) for p in polygons]
    if not geometries:
        return None, {'no_polygons':1}
    return geometries[0] if len(geometries)==1 else shapely.MultiPolygon(geometries), errors


def geometry_key(geometry):
    return hashlib.sha256(shapely.to_wkb(shapely.normalize(geometry))).hexdigest()


def repair_geometry(geometry):
    """Only accept simple-ring self-touch repairs; multipart/holes need review.
    Total area alone cannot rule out cancelling changes between rings/components.
    """
    preview=shapely.make_valid(geometry)
    area=geometry.area
    change=abs(preview.area-area)/area if np.isfinite(area) and area>0 else None
    simple_source=(geometry.geom_type=='Polygon' and not geometry.interiors and
        str(shapely.is_valid_reason(geometry)).startswith('Ring Self-intersection'))
    accepted=(simple_source and preview.is_valid and not preview.is_empty and
        preview.geom_type in {'Polygon','MultiPolygon'} and change is not None and change<=1e-9)
    return preview if accepted else None,preview,change


def geojson_orientation(g):
    if g.geom_type=='Polygon':return orient(g,sign=1.)
    if g.geom_type=='MultiPolygon':return shapely.MultiPolygon([orient(p,sign=1.) for p in g.geoms])
    if g.geom_type=='GeometryCollection':return shapely.GeometryCollection([geojson_orientation(p) for p in g.geoms])
    return g


def overlap_metrics(a,b):
    area = a.intersection(b).area
    if area <= 0:
        return 0.,0.,0.
    return area,area/(a.area+b.area-area),area/min(a.area,b.area)


def write_csv(name,rows,fields=None):
    fields = fields or list(rows[0])
    with (OUT/name).open('w',newline='',encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(rows)


def write_geojson(name,records,geometries,indices):
    # Stream to avoid constructing a second national geometry copy in memory.
    with (OUT/name).open('w',encoding='utf-8') as f:
        f.write('{"type":"FeatureCollection","features":[')
        for j,i in enumerate(indices):
            if j:f.write(',')
            g=geometries[i]
            feature={'type':'Feature','id':records[i]['polygon_id'],'properties':records[i],
                'geometry':shapely.geometry.mapping(geojson_orientation(g)) if g is not None and g.is_valid else None}
            json.dump(feature,f,ensure_ascii=False,allow_nan=False)
        f.write(']}')


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    boundary_path=ROOT/'data/raw/vietnam.geojson'
    boundary=shapely.union_all([shapely.geometry.shape(f['geometry']) for f in json.loads(boundary_path.read_text(encoding='utf-8'))['features']])
    if not boundary.is_valid:raise ValueError('Invalid research country geometry')
    metadata_path=ROOT/'data/raw/search_candidates/11095611_metadata.json'
    records,metric,wgs,inputs,per_source,history=[],[],[],[boundary_path,metadata_path],{},{}
    previews=[]
    for event,(year,expected,epsg) in EVENTS.items():
        path=next(SOURCE.rglob(event+'_landslides.shp'))
        source_crs=CRS.from_wkt(path.with_suffix('.prj').read_text())
        if source_crs.to_epsg()!=epsg:raise ValueError(f'{event}: unexpected CRS')
        reader=shapefile.Reader(str(path))
        if len(reader)!=expected:raise ValueError(f'{event}: source count changed')
        inputs.extend(path.with_suffix(s) for s in ['.shp','.shx','.dbf','.prj','.cpg','.shp.xml'])
        history[event]=[e.text for e in ET.parse(path.with_suffix('.shp.xml')).iter('Process') if e.text]
        field_counts={}; areas=[]
        for index,item in enumerate(reader.iterShapeRecords()):
            attrs=item.record.as_dict();flags=[]
            for key in ['gridcode','Landslide']:
                if key in attrs:field_counts.setdefault(key,Counter())[str(attrs[key])]+=1
            geometry,errors=polygon_from_shape(item.shape)
            if errors:flags.extend('ring_'+k+':'+str(v) for k,v in sorted(errors.items()))
            gm=gw=preview_wgs=None;area=None;inside=False;valid=False;reason='ring_structure_unresolved'
            source_valid=False;source_reason=reason;original_area=None;repair_change=None;repair_status='RING_AMBIGUOUS_NOT_REPAIRED'
            if geometry is not None:
                gm=reproject(geometry,source_crs,'EPSG:32648')
                valid=bool(not gm.is_empty and gm.is_valid and gm.area>0)
                reason=str(shapely.is_valid_reason(gm))
                source_valid=valid;source_reason=reason;original_area=float(gm.area)
                repair_status='NOT_NEEDED'
                if not valid:
                    repaired,preview,repair_change=repair_geometry(gm)
                    preview_wgs=reproject(preview,'EPSG:32648','EPSG:4326')
                    if repaired is not None:
                        gm=repaired;valid=True;reason=str(shapely.is_valid_reason(gm))
                        repair_status='AREA_PRESERVING_MAKE_VALID'
                        flags.append('source_geometry_repaired_area_preserved')
                    else:repair_status='REPAIR_REQUIRES_REVIEW'
                if valid:
                    gw=reproject(gm,'EPSG:32648','EPSG:4326')
                    valid=bool(gw.is_valid and not gw.is_empty)
                    if not valid:reason='WGS84: '+str(shapely.is_valid_reason(gw))
                    if valid:
                        area=float(gm.area);areas.append(area);inside=bool(boundary.covers(gw))
                        if not inside:flags.append('not_fully_within_research_boundary')
            if not valid:flags.append('invalid_or_unresolved_geometry')
            row={'polygon_id':f'central_vietnam:{event}:{index}','inventory_event':event,
                'publication_associated_year':year,'source_row_zero_based':index,
                'source_crs':source_crs.to_string(),'comparison_crs':'EPSG:32648',
                'geometry_valid':valid,'geometry_validity_reason':reason,'area_m2_utm48':area,
                'source_geometry_valid':source_valid,'source_geometry_validity_reason':source_reason,
                'source_geometry_area_m2_utm48':original_area,'geometry_repair_status':repair_status,
                'repair_relative_area_change':repair_change,
                'inside_research_boundary':inside,'source_gridcode':attrs.get('gridcode',''),
                'source_Landslide':attrs.get('Landslide',''),'source_attributes_json':json.dumps(attrs,sort_keys=True),
                'source_url':SOURCE_URL,'inventory_membership':'publication_landslide_inventory',
                'binary_label':None,'label_semantics':'GIS_codes_not_verified_binary_labels',
                'occurrence_date_verified':False,'geometry_duplicate_of':'','flags':';'.join(flags),
                'geometry_candidate':valid and inside,'training_ready':False}
            records.append(row);metric.append(gm if valid else None);wgs.append(gw if valid else None)
            previews.append(preview_wgs)
        per_source[event]={'input_polygons':len(reader),'source_crs':source_crs.to_string(),
            'source_field_counts':{k:dict(v) for k,v in field_counts.items()},
            'valid_geometry_area_sum_km2':sum(areas)/1e6}
        print('READ',event,len(reader),flush=True)
    seen={};exact=[]
    for i,row in enumerate(records):
        if metric[i] is None:continue
        key=(row['inventory_event'],geometry_key(metric[i]))
        if key in seen:
            row['geometry_duplicate_of']=records[seen[key]]['polygon_id']
            row['flags']+=';same_event_identical_geometry_needs_review'
            row['geometry_candidate']=False
            exact.append({'polygon_id':row['polygon_id'],'same_geometry_as':row['geometry_duplicate_of'],'action':'REVIEW_NO_SOURCE_RECORD_DELETED'})
        else:seen[key]=i
    valid_indices=[i for i,g in enumerate(metric) if g is not None]
    tree=shapely.STRtree([metric[i] for i in valid_indices]);overlaps=[];positive_pairs=0
    for local,i in enumerate(valid_indices):
        for other in tree.query(metric[i],predicate='intersects'):
            if other<=local:continue
            j=valid_indices[other];area,iou,contained=overlap_metrics(metric[i],metric[j])
            if area<=0:continue
            positive_pairs+=1
            if iou>=.95 or contained>=.95:
                overlaps.append({'polygon_a':records[i]['polygon_id'],'polygon_b':records[j]['polygon_id'],
                    'same_event':records[i]['inventory_event']==records[j]['inventory_event'],
                    'intersection_area_m2':area,'iou':iou,'smaller_polygon_overlap_fraction':contained,
                    'action':'REVIEW_NO_AUTOMATIC_MERGE_CROSS_EVENT_RECURRENCE_POSSIBLE'})
    point_path=ROOT/'data/processed/label_audit/all_audited_records.csv';inputs.append(point_path)
    matches=[]
    with point_path.open(encoding='utf-8-sig',newline='') as f:
        for row in csv.DictReader(f):
            if row['coordinate_valid']!='True':continue
            x,y=transform('EPSG:4326','EPSG:32648',[float(row['longitude'])],[float(row['latitude'])])
            point=shapely.Point(x[0],y[0])
            for local in tree.query(point,predicate='intersects'):
                poly=records[valid_indices[local]]
                matches.append({'existing_record_id':row['record_id'],'polygon_id':poly['polygon_id'],
                    'point_catalog_date':row['catalog_date'],'polygon_publication_year':poly['publication_associated_year'],
                    'same_calendar_year':row['catalog_date'][:4]==str(poly['publication_associated_year']),
                    'point_location_uncertainty_m':row['reported_location_uncertainty_m'],
                    'relation':'POINT_IN_POLYGON_ONLY_NOT_CONFIRMED_SAME_EVENT'})
    write_csv('all_polygon_records.csv',records)
    write_csv('geometry_duplicate_review.csv',exact,['polygon_id','same_geometry_as','action'])
    write_csv('high_overlap_review.csv',overlaps,['polygon_a','polygon_b','same_event','intersection_area_m2','iou','smaller_polygon_overlap_fraction','action'])
    write_csv('existing_points_contained.csv',matches,['existing_record_id','polygon_id','point_catalog_date','polygon_publication_year','same_calendar_year','point_location_uncertainty_m','relation'])
    write_geojson('normalized_polygons_wgs84.geojson',records,wgs,range(len(records)))
    write_geojson('geometry_candidates_wgs84.geojson',records,wgs,[i for i,r in enumerate(records) if r['geometry_candidate']])
    write_geojson('repair_previews_wgs84.geojson',records,previews,[i for i,g in enumerate(previews) if g is not None])
    (OUT/'source_processing_history.json').write_text(json.dumps(history,indent=2),encoding='utf-8')
    summary={'generated_utc':datetime.now(timezone.utc).isoformat(),'input_polygons':len(records),
        'per_source':per_source,'valid_geometry_records':sum(r['geometry_valid'] for r in records),
        'source_valid_geometry_records':sum(r['source_geometry_valid'] for r in records),
        'repair_status_counts':dict(Counter(r['geometry_repair_status'] for r in records)),
        'repair_policy':'Only single Polygon, no holes, Ring Self-intersection; valid polygonal make_valid output, area delta<=1e-9. Other invalid multipart/holed/collapsed/area-changing cases remain held with previews.',
        'geometry_candidates':sum(r['geometry_candidate'] for r in records),
        'held_geometry_records':sum(not r['geometry_candidate'] for r in records),
        'same_event_identical_geometry_records':len(exact),'positive_area_overlap_pairs':positive_pairs,
        'high_overlap_review_pairs':len(overlaps),'existing_point_polygon_relations':len(matches),
        'flag_counts':dict(Counter(flag for r in records for flag in r['flags'].split(';') if flag)),
        'binary_labels_generated':0,'existing_inventory_rows_merged':0,'training_ready':False,
        'source_metadata_warning':'Zenodo description says Molave 11575; supplied shapefile and published article say 10257. Count discrepancy retained, no records invented.',
        'source_note':'Polygon membership and GIS codes do not establish independent binary labels, precise dates or monitoring completeness.',
        'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}}
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k not in ['per_source','source_sha256']},indent=2),flush=True)


if __name__=='__main__':main()
