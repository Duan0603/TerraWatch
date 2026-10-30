"""Nationwide raster exports to Google Drive. Requires own registered GEE project.
Not an as-issued forecast dataset: IMERG historical revisions are retrospective.
"""
import argparse
import json
from datetime import datetime
from pathlib import Path
import ee


def create_task(kind, country, start_date=None, end_date=None):
    name = f'vietnam_{kind}'
    if kind == 'terrain':
        dem = ee.ImageCollection('COPERNICUS/DEM/GLO30_2024_1').select('DEM').mosaic().setDefaultProjection('EPSG:32648', None, 30)
        image = dem.rename('elevation_m').addBands(ee.Terrain.slope(dem).rename('slope_deg'))
        scale, crs = 30, 'EPSG:32648'
    elif kind == 'soil':
        image = ee.Image.cat([
            ee.Image('projects/soilgrids-isric/clay_mean').select('clay_0-5cm_mean').divide(10).rename('clay_pct'),
            ee.Image('projects/soilgrids-isric/sand_mean').select('sand_0-5cm_mean').divide(10).rename('sand_pct'),
            ee.Image('projects/soilgrids-isric/bdod_mean').select('bdod_0-5cm_mean').divide(100).rename('bulk_density_g_cm3')])
        scale, crs = 250, 'EPSG:32648'
    else:
        if not start_date or not end_date:
            raise ValueError('rain requires start and end')
        start, end = (datetime.strptime(x, '%Y-%m-%d') for x in [start_date, end_date])
        hours = int((end - start).total_seconds() / 3600)
        if not 1 <= hours <= 744:
            raise ValueError('Use 1..744 hours per job (max 31 days)')
        collection = ee.ImageCollection('NASA/GPM_L3/IMERG_V07').select('precipitation')
        def hourly(i):
            time = ee.Date(start_date).advance(i, 'hour')
            halfhours = collection.filterDate(time, time.advance(1, 'hour'))
            # mm/hour * 0.5 hour -> mm; mask when either half hour is missing.
            missing = ee.Image.constant(0).rename('precipitation').updateMask(ee.Image.constant(0))
            complete = halfhours.sum().multiply(.5).updateMask(halfhours.count().eq(2))
            value = ee.Image(ee.Algorithms.If(halfhours.size().eq(2), complete, missing))
            return value.rename('mm').set('system:index', time.format('YYYYMMdd_HH'))
        image = ee.ImageCollection.fromImages(ee.List.sequence(0, hours - 1).map(hourly)).toBands()
        scale, crs = 11132, 'EPSG:4326'
        name += '_' + start_date.replace('-', '') + '_' + end_date.replace('-', '')
    task = ee.batch.Export.image.toDrive(image=image.clip(country).toFloat(), description=name,
        folder='GeoSentry_Vietnam', fileNamePrefix=name, region=country.bounds(), scale=scale, crs=crs,
        maxPixels=2e10, fileDimensions=1024 if kind == 'rain' else 8192,
        skipEmptyTiles=True, fileFormat='GeoTIFF',
        formatOptions={'cloudOptimized': True, 'noData': -9999})
    return task


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--project', required=True)
    p.add_argument('--kind', choices=['terrain', 'soil', 'rain'], required=True)
    p.add_argument('--start', help='UTC inclusive, YYYY-MM-DD')
    p.add_argument('--end', help='UTC exclusive, YYYY-MM-DD, max 31 days')
    p.add_argument('--submit', action='store_true')
    args = p.parse_args()
    ee.Initialize(project=args.project)
    raw = Path(__file__).resolve().parent / 'data' / 'raw'
    country = ee.FeatureCollection(json.loads((raw / 'vietnam.geojson').read_text(encoding='utf-8'))).geometry()
    task = create_task(args.kind, country, args.start, args.end)
    if args.submit:
        task.start()
        print(json.dumps({'task_id': task.id, 'status': task.status()}, default=str))
    else:
        print('Prepared; add --submit to queue export. NO data downloaded yet.')


if __name__ == '__main__':
    main()
