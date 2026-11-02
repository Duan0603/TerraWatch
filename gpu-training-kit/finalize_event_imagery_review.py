"""Pin visual notes, create review search boxes and verify retrospective crops."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from PIL import Image, ImageDraw
from rasterio.warp import transform
from rasterio.windows import Window

from prepare_event_imagery_review import crop_grid
from verify_public_event_cases import verify_pins

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'data/processed/event_imagery_review'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    summary_path = OUT / 'summary.json'
    summary = json.loads(summary_path.read_text(encoding='utf-8'))
    verify_pins(summary['source_sha256'])
    for name, digest in summary['output_sha256'].items():
        if sha(OUT / name) != digest:
            raise ValueError('Changed imagery output: ' + name)
    note_path = ROOT / 'event_imagery_visual_review.json'
    notes = json.loads(note_path.read_text(encoding='utf-8'))
    lookup = {(r['case_id'], r['side'], r['rank']): r for r in summary['previews'] if 'path' in r}
    if len(notes['previews']) != len(lookup):
        raise ValueError('Every displayed crop needs a pinned visual note')
    seen = set()
    for note in notes['previews']:
        key = (note['case_id'], note['side'], note['rank'])
        expected = lookup[key]
        if key in seen or any(note[k] != expected[k] for k in ['item_id', 'path', 'sha256', 'sensing_time_utc']):
            raise ValueError('Visual note does not match selected crop')
        if sha(ROOT / expected['path']) != expected['sha256']:
            raise ValueError('Visual note crop bytes changed')
        seen.add(key)
    case_ids = [case['case_id'] for case in notes['cases']]
    if len(set(case_ids)) != len(case_ids) or set(case_ids) != set(summary['aoi']):
        raise ValueError('Visual case decisions must cover each AOI exactly once')
    rows, features, panels = [], [], []
    for case in notes['cases']:
        case_id = case['case_id']
        before = lookup[(case_id, 'before', case['before_rank'])]
        after = lookup[(case_id, 'after', case['after_rank'])]
        earliest = lookup[(case_id, 'after', case['earliest_supporting_after_rank'])]
        if not pd.Timestamp(before['sensing_time_utc']) < pd.Timestamp(earliest['sensing_time_utc']) <= pd.Timestamp(after['sensing_time_utc']):
            raise ValueError('Invalid visual change bracket')
        rows.append(dict(case_id=case_id, decision=case['decision'],
                         before_utc=before['sensing_time_utc'], after_utc=after['sensing_time_utc'],
                         earliest_supporting_after_utc=earliest['sensing_time_utc'],
                         imagery_change_bracket_days=(pd.Timestamp(earliest['sensing_time_utc']) - pd.Timestamp(before['sensing_time_utc'])).total_seconds()/86400,
                         verified_initiation_location=False, verified_event_time=False,
                         binary_label='', training_ready=False))
        with rasterio.open(ROOT / after['path']) as ds:
            for box in case['review_boxes']:
                left, top, right, bottom = box['pixel_box']
                if not (0 <= left < right <= ds.width and 0 <= top < bottom <= ds.height):
                    raise ValueError('Review box outside crop')
                xy = [ds.transform * p for p in [(left, top), (right, top), (right, bottom), (left, bottom), (left, top)]]
                xx, yy = transform(ds.crs, 'EPSG:4326', *zip(*xy))
                features.append(dict(type='Feature', geometry=dict(type='Polygon', coordinates=[list(map(list, zip(xx, yy)))]),
                                     properties=dict(case_id=case_id, name=box['name'],
                                                     geometry_role='SEARCH_BOX_NOT_LANDSLIDE_FOOTPRINT',
                                                     reviewer=notes['reviewer'], source_preview=after['path'],
                                                     source_sha256=after['sha256'], binary_label=None,
                                                     verified_initiation_location=False, training_ready=False)))
        # Detail sheets retain native evidence pixels; enlargement is display only.
        bounds = (280, 40, 490, 420) if case_id.startswith('news_lang') else (120, 80, 280, 280)
        zoom = 2 if case_id.startswith('news_lang') else 3
        width, height = (bounds[2]-bounds[0])*zoom, (bounds[3]-bounds[1])*zoom
        canvas = Image.new('RGB', (2*width, height+75), 'white')
        draw = ImageDraw.Draw(canvas)
        draw.text((8, 5), case_id + ' | Display enlarged; source resolution 10 m. Boxes are review areas only.', fill='black')
        for column, record in enumerate([before, after]):
            with rasterio.open(ROOT / record['path']) as ds:
                image = Image.fromarray(np.moveaxis(ds.read(), 0, 2)).crop(bounds).resize((width, height), Image.Resampling.NEAREST)
            canvas.paste(image, (column*width, 45))
            draw.text((column*width+8, 25), record['side'].upper()+' '+record['sensing_time_utc'][:10], fill='black')
            for box in case['review_boxes']:
                l, t, r, b = box['pixel_box']
                draw.rectangle((column*width+(l-bounds[0])*zoom, 45+(t-bounds[1])*zoom,
                                column*width+(r-bounds[0])*zoom, 45+(b-bounds[1])*zoom), outline='magenta', width=2)
        draw.text((8, height+52), 'Copernicus Sentinel-2 / ESA, accessed via Microsoft Planetary Computer. Retrospective evidence, no labels.', fill='black')
        path = OUT / (case_id + '_detail.png')
        canvas.save(path)
        panels.append(path)
    pd.DataFrame(rows).to_csv(OUT / 'visual_findings.csv', index=False, encoding='utf-8-sig')
    (OUT / 'review_search_areas.geojson').write_text(json.dumps(dict(type='FeatureCollection', features=features), indent=2), encoding='utf-8')
    # Independently sample source SCL at target pixel centres, without production reproject().
    scores = pd.read_csv(OUT / 'scene_aoi_quality.csv')
    crosschecked = 0
    for case_id, region in summary['aoi'].items():
        grid, size = crop_grid(region['lon'], region['lat'], 500, 20)
        rr, cc = np.indices((size, size))
        xx = grid.c + (cc.ravel()+.5)*grid.a
        yy = grid.f + (rr.ravel()+.5)*grid.e
        for key, preview in lookup.items():
            if key[0] != case_id:
                continue
            scl = ROOT / 'data/raw/event_imagery_review/scl' / (preview['item_id']+'.tif')
            with rasterio.open(scl) as ds:
                sx, sy = transform('EPSG:32648', ds.crs, xx.tolist(), yy.tolist())
                source_rows, source_cols = map(np.array, rasterio.transform.rowcol(ds.transform, sx, sy))
                r0, c0, r1, c1 = source_rows.min(), source_cols.min(), source_rows.max()+1, source_cols.max()+1
                raw = ds.read(1, window=Window(c0, r0, c1-c0, r1-r0))
                values = raw[source_rows-r0, source_cols-c0]
                fraction = np.isin(values, [4, 5, 6]).mean()
            expected = scores[(scores.case_id==case_id)&(scores.item_id==preview['item_id'])].iloc[0]
            if not np.isclose(fraction, expected.pin_core_visible_surface_fraction, atol=1e-12):
                raise ValueError('Independent SCL centre sample differs')
            crosschecked += 1
    qa = dict(cases_screened=len(rows), visual_notes_pinned=len(seen), reference_crops=len(lookup),
              review_search_boxes_not_footprints=len(features), independent_scl_core_checks=crosschecked,
              verified_training_labels_created=0, verified_negative_labels_created=0,
              training_ready=False,
              source_sha256={p.relative_to(ROOT).as_posix(): sha(p) for p in [summary_path, note_path, Path(__file__)]},
              output_sha256={p.relative_to(OUT).as_posix(): sha(p) for p in [OUT/'visual_findings.csv', OUT/'review_search_areas.geojson', *panels]})
    (OUT / 'visual_review_qa.json').write_text(json.dumps(qa, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in qa.items() if not k.endswith('sha256')}, indent=2))


if __name__ == '__main__':
    main()
