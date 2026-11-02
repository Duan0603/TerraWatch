"""Digitize a held visual candidate; compare dates, terrain and fixed-grid relations."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
import shapely.geometry
import shapely.ops
from PIL import Image, ImageDraw
from rasterio.features import geometry_mask
from rasterio.warp import reproject, Resampling, transform, transform_geom

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'data/processed/lang_nu_delineation'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def output_directory(name):
    base = (ROOT / 'data/processed').resolve()
    if not isinstance(name,str) or not name or name in {'.','..'} or Path(name).name != name:
        raise ValueError('Output must be a direct processed-data subdirectory')
    path = (base / name).resolve()
    if path.parent != base:
        raise ValueError('Output must be a direct processed-data subdirectory')
    return path


def polygon_from_pixels(outer, holes, grid, width, height):
    rings = [outer, *holes]
    if any(len(ring) < 4 or ring[0] != ring[-1] for ring in rings):
        raise ValueError('Explicit closed rings required')
    if any(not (0 <= x <= width and 0 <= y <= height) for ring in rings for x, y in ring):
        raise ValueError('Vertices outside source crop')
    polygon = shapely.geometry.Polygon([grid * tuple(p) for p in outer],
                                      [[grid * tuple(p) for p in ring] for ring in holes])
    if polygon.is_empty or not polygon.is_valid or polygon.area <= 0:
        raise ValueError('Invalid digitization; no automatic repairs')
    return polygon


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',default='lang_nu_delineation.json')
    args=parser.parse_args()
    config_path = ROOT / args.config
    config = json.loads(config_path.read_text(encoding='utf-8'))
    global OUT
    OUT = output_directory(config['output_subdir'])
    image_dir = ROOT / 'data/processed/event_imagery_review'
    summary_path = image_dir / 'summary.json'
    visual_qa_path = image_dir / 'visual_review_qa.json'
    summary = json.loads(summary_path.read_text(encoding='utf-8'))
    visual_qa = json.loads(visual_qa_path.read_text(encoding='utf-8'))
    for name, digest in summary['source_sha256'].items():
        if sha(ROOT / name) != digest:
            raise ValueError('Changed imagery source: ' + name)
    for manifest in [summary, visual_qa]:
        for name, digest in manifest['output_sha256'].items():
            if sha(image_dir / name) != digest:
                raise ValueError('Changed imagery output: ' + name)
    for name, digest in visual_qa['source_sha256'].items():
        if sha(ROOT / name) != digest:
            raise ValueError('Changed visual source: ' + name)
    path = ROOT / config['reference_preview']
    if sha(path) != config['reference_sha256']:
        raise ValueError('Changed digitizing reference')
    previews = [r for r in summary['previews'] if r.get('case_id') == config['case_id'] and 'path' in r]
    if not any(r['path'] == config['reference_preview'] and r['sha256'] == config['reference_sha256'] for r in previews):
        raise ValueError('Digitizing reference outside current imagery selection')
    with rasterio.open(path) as ref:
        if ref.crs.to_epsg() != 32648 or ref.res != (10., 10.):
            raise ValueError('Unexpected digitizing grid')
        grid, width, height = ref.transform, ref.width, ref.height
    polygon = polygon_from_pixels(config['outer'], config['holes'], grid, width, height)
    OUT.mkdir(parents=True, exist_ok=True)
    grid_dir = ROOT / 'data/processed/assessment_grid'
    grid_summary_path = grid_dir / 'summary.json'
    grid_path = grid_dir / 'national_grid.csv'
    grid_summary = json.loads(grid_summary_path.read_text(encoding='utf-8'))
    if sha(grid_path) != grid_summary['output_sha256'][grid_path.name]:
        raise ValueError('Changed fixed assessment grid')
    national_grid = pd.read_csv(grid_path, keep_default_na=False).set_index('unit_id')
    common = dict(case_id=config['case_id'], geometry_role=config['geometry_role'],
                  reviewer=config['reviewer'], reference_preview=config['reference_preview'],
                  reference_sha256=config['reference_sha256'], partial_downstream_extent=True,
                  event_date_verified=False, verified_initiation_geometry=False,
                  empirical_location_uncertainty_m=None, binary_label=None, training_ready=False)
    feature = dict(type='Feature', geometry=transform_geom('EPSG:32648', 'EPSG:4326', shapely.geometry.mapping(polygon)),
                   properties=dict(common, candidate_area_m2=polygon.area))
    (OUT / 'candidate_wgs84.geojson').write_text(json.dumps(dict(type='FeatureCollection', features=[feature]), indent=2), encoding='utf-8')
    projected = dict(type='FeatureCollection', crs=dict(type='name', properties=dict(name='EPSG:32648')),
                     features=[dict(type='Feature', geometry=shapely.geometry.mapping(polygon), properties=feature['properties'])])
    (OUT / 'candidate_utm48.geojson').write_text(json.dumps(projected, indent=2), encoding='utf-8')
    uncertain = []
    for edge in config['uncertain_edges']:
        line = shapely.geometry.LineString([grid * tuple(p) for p in edge['pixels']])
        uncertain.append(dict(type='Feature', geometry=transform_geom('EPSG:32648', 'EPSG:4326', shapely.geometry.mapping(line)),
                              properties=dict(name=edge['name'], reason=edge['reason'], training_ready=False)))
    (OUT / 'uncertain_edges.geojson').write_text(json.dumps(dict(type='FeatureCollection', features=uncertain), indent=2), encoding='utf-8')
    mask10 = geometry_mask([shapely.geometry.mapping(polygon)], (height, width), grid, invert=True)
    quality, panels = [], []
    selected = [r for r in previews if (r['side'], r['rank']) in [('before', 1), ('after', 1), ('after', 2)]]
    terrain_path = ROOT / config['terrain_raster']
    with rasterio.open(terrain_path) as terrain:
        if terrain.crs.to_epsg() != 32648 or terrain.descriptions[0] != 'elevation_m':
            raise ValueError('Unexpected terrain raster')
        xy = [grid * (x+.5, y+.5) for x, y in config['terrain_pixel_samples']]
        samples = [float(v[0]) for v in terrain.sample(xy, masked=True)]
        if not np.isfinite(samples).all():
            raise ValueError('Missing terrain sample')
    xx, yy = transform('EPSG:32648', 'EPSG:4326', *zip(*xy))
    pd.DataFrame([dict(sample_index=i, pixel_x=p[0], pixel_y=p[1], longitude=lon, latitude=lat,
                       elevation_m=z, inside_candidate_geometry=polygon.covers(shapely.geometry.Point(xy[i-1])),
                       role='ILLUSTRATIVE_TERRAIN_SAMPLE_NOT_VERIFIED_INITIATION', training_ready=False)
                  for i, (p, lon, lat, z) in enumerate(zip(config['terrain_pixel_samples'], xx, yy, samples), 1)]).to_csv(OUT/'terrain_samples.csv', index=False)
    for record in selected:
        rgb_path = ROOT / record['path']
        if sha(rgb_path) != record['sha256']:
            raise ValueError('Changed consumed RGB')
        scl_path = ROOT / 'data/raw/event_imagery_review/scl' / (record['item_id']+'.tif')
        values = np.zeros((height, width), dtype='uint8')
        with rasterio.open(scl_path) as scl:
            reproject(rasterio.band(scl, 1), values, src_transform=scl.transform, src_crs=scl.crs,
                      dst_transform=grid, dst_crs='EPSG:32648', src_nodata=0, dst_nodata=0, resampling=Resampling.nearest)
        pixels = values[mask10]
        quality.append(dict(side=record['side'], rank=record['rank'], sensing_time_utc=record['sensing_time_utc'],
                            candidate_sampled_pixels=len(pixels), scl_surface_fraction=float(np.isin(pixels,[4,5,6]).mean()),
                            scl_cloud_shadow_fraction=float(np.isin(pixels,[3,8,9,10]).mean()),
                            note='Algorithm QA only; visual boundary remains provisional', training_ready=False))
        with rasterio.open(rgb_path) as ds:
            rgb = np.moveaxis(ds.read(), 0, 2)
        bounds, zoom = config['display_pixel_bounds'], config['display_zoom']
        panel = Image.fromarray(rgb).crop(bounds).resize(((bounds[2]-bounds[0])*zoom,(bounds[3]-bounds[1])*zoom), Image.Resampling.NEAREST)
        draw = ImageDraw.Draw(panel)
        for ring in [config['outer'], *config['holes']]:
            draw.line([((x-bounds[0])*zoom,(y-bounds[1])*zoom) for x,y in ring],fill='cyan',width=2)
        for edge in config['uncertain_edges']:
            draw.line([((x-bounds[0])*zoom,(y-bounds[1])*zoom) for x,y in edge['pixels']],fill='orange',width=4)
        panels.append((record, panel))
    comparison = Image.new('RGB', (panels[0][1].width*3,panels[0][1].height+85),'white')
    draw = ImageDraw.Draw(comparison)
    draw.text((8,7),config['display_title']+': provisional surface change, NOT verified event/initiation boundary. Native 10 m pixels.',fill='black')
    for i,(record,panel) in enumerate(panels):
        comparison.paste(panel,(i*panel.width,45))
        draw.text((i*panel.width+8,27),record['side'].upper()+' '+record['sensing_time_utc'][:10],fill='black')
    draw.text((8,comparison.height-30),'Cyan: provisional outline + excluded vegetation islands. Orange: unresolved edge. Copernicus Sentinel-2 / ESA via Microsoft.',fill='black')
    comparison.save(OUT / 'candidate_comparison.png')
    pd.DataFrame(quality).to_csv(OUT/'candidate_image_quality.csv',index=False)
    sensitivity = [dict(offset_m=offset, scenario_area_m2=polygon.buffer(offset).area,
                        relative_area_change=(polygon.buffer(offset).area/polygon.area)-1,
                        interpretation='HYPOTHETICAL_BOUNDARY_OFFSET_NOT_EMPIRICAL_ERROR',training_ready=False)
                   for offset in [0,*config['boundary_sensitivity_offsets_m']]]
    pd.DataFrame(sensitivity).to_csv(OUT/'boundary_sensitivity.csv',index=False)
    relations=[]
    left,bottom,right,top=polygon.bounds
    for x in range(int(left//1000)*1000,int(right//1000)*1000+1,1000):
        for y in range(int(bottom//1000)*1000,int(top//1000)*1000+1,1000):
            area=polygon.intersection(shapely.geometry.box(x,y,x+1000,y+1000)).area
            if area>0:
                unit_id=f'UTM48N_1km_{x}_{y}'
                if unit_id not in national_grid.index or national_grid.loc[unit_id,'grid_version'] != grid_summary['grid_version']:
                    raise ValueError('Candidate outside pinned national grid')
                relations.append(dict(grid_version=grid_summary['grid_version'],unit_id=unit_id,candidate_overlap_area_m2=area,
                                      candidate_area_fraction=area/polygon.area, unit_area_fraction=area/1_000_000,
                                      relation='CANDIDATE_GEOMETRY_OVERLAP_ONLY_NOT_POSITIVE_LABEL',binary_label='',training_ready=False))
    if not np.isclose(sum(r['candidate_overlap_area_m2'] for r in relations),polygon.area):
        raise ValueError('Grid intersection area does not close')
    pd.DataFrame(relations).to_csv(OUT/'grid_relations.csv',index=False)
    summary_out=dict(case_id=config['case_id'],candidate_area_m2=polygon.area,candidate_area_ha=polygon.area/10000,
                     interior_vegetation_holes=len(polygon.interiors), grid_relations_not_labels=len(relations),
                     terrain_sample_elevations_m=samples, limitations=config['limitations'],training_labels_created=0,
                     verified_initiation_geometry=False,training_ready=False,
                     source_sha256={p.relative_to(ROOT).as_posix():sha(p) for p in
                                    [config_path,Path(__file__),summary_path,visual_qa_path,terrain_path,grid_summary_path,grid_path]},
                     output_sha256={p.name:sha(p) for p in OUT.iterdir() if p.suffix in {'.geojson','.csv','.png'}})
    (OUT/'summary.json').write_text(json.dumps(summary_out,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in summary_out.items() if not k.endswith('sha256')},indent=2))


if __name__ == '__main__':
    main()
