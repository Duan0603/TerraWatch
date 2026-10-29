"""Nationwide raster exports to Google Drive. Requires own registered GEE project.
Not an as-issued forecast dataset: IMERG historical revisions are retrospective.
"""
import argparse
import json
from datetime import datetime
from pathlib import Path
import ee


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--project', required=True)
    p.add_argument('--kind', choices=['terrain', 'soil', 'rain'], required=True)
    p.add_argument('--start', help='UTC inclusive; rainfall only, YYYY-MM-DD')
    p.add_argument('--end', help='UTC exclusive; rainfall only, max 31 days per export')
    p.add_argument('--submit', action='store_true', help='Without this flag only describe task')
    args = p.parse_args()
    ee.Initialize(project=args.project)
    raw = Path(__file__).resolve().parent / 'data' / 'raw'
    country = ee.FeatureCollection(json.loads((raw / 'vietnam.geojson').read_text(encoding='utf-8'))).geometry()
    name = f'vietnam_{args.kind}'
    if args.kind == 'terrain':
        dem = ee.ImageCollection('COPERNICUS/DEM/GLO30_2024_1').select('DEM').mosaic().setDefaultProjection('EPSG:32648', None, 30)
        image = dem.rename('elevation_m').addBands(ee.Terrain.slope(dem).rename('slope_deg'))
        scale, crs = 30, 'EPSG:32648'
    elif args.kind == 'soil':
        image = ee.Image.cat([
            ee.Image('projects/soilgrids-isric/clay_mean').select('clay_0-5cm_mean').divide(10).rename('clay_pct'),
            ee.Image('projects/soilgrids-isric/sand_mean').select('sand_0-5cm_mean').divide(10).rename('sand_pct'),
            ee.Image('projects/soilgrids-isric/bdod_mean').select('bdod_0-5cm_mean').divide(100).rename('bulk_density_g_cm3')])
        scale, crs = 250, 'EPSG:32648'
    else:
        if not args.start or not args.end:
            p.error('rain requires --start and --end')
        start, end = (datetime.strptime(x, '%Y-%m-%d') for x in [args.start, args.end])
        hours = int((end - start).total_seconds() / 3600)
        if not 1 <= hours <= 744:
            p.error('Use 1..744 hours per job (max 31 days)')
        collection = ee.ImageCollection('NASA/GPM_L3/IMERG_V07').select('precipitation')
        def hourly(i):
            time = ee.Date(args.start).advance(i, 'hour')
            halfhours = collection.filterDate(time, time.advance(1, 'hour'))
            # mm/hour * 0.5 hour -> mm; mask when either half hour is missing.
            return halfhours.sum().multiply(.5).updateMask(halfhours.count().eq(2)).rename('mm').set('system:index', time.format('YYYYMMdd_HH'))
        image = ee.ImageCollection.fromImages(ee.List.sequence(0, hours - 1).map(hourly)).toBands()
        scale, crs = 11132, 'EPSG:4326'
        name += '_' + args.start.replace('-', '') + '_' + args.end.replace('-', '')
    task = ee.batch.Export.image.toDrive(image=image.clip(country).toFloat(), description=name,
        folder='GeoSentry_Vietnam', fileNamePrefix=name, region=country.bounds(), scale=scale, crs=crs,
        maxPixels=2e10, fileDimensions=1024 if args.kind == 'rain' else 8192,
        skipEmptyTiles=True, fileFormat='GeoTIFF',
        formatOptions={'cloudOptimized': True, 'noData': -9999})
    if args.submit:
        task.start()
        print(json.dumps({'task_id': task.id, 'description': name, 'status': task.status()}, default=str))
    else:
        print(name, 'prepared; add --submit to queue export. NO data downloaded yet.')


if __name__ == '__main__':
    main()
