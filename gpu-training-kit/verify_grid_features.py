"""Check full fixed-grid outputs and cross-check samples with polygon intersections."""
import hashlib
import json
from contextlib import ExitStack
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from shapely.geometry import box

from prepare_grid_features import ROOT, BANDS
from prepare_polygon_features import zonal


def main():
    base = ROOT/'data/processed'
    grid = pd.read_csv(base/'assessment_grid/national_grid.csv', keep_default_na=False)
    frames, summaries = {}, {}
    for scope in ['evidence','national']:
        folder = base/('grid_static_features_'+scope)
        summary = json.loads((folder/'summary.json').read_text(encoding='utf-8'))
        path = folder/'fixed_unit_static_features.csv'
        if hashlib.sha256(path.read_bytes()).hexdigest() != summary['output_sha256']:
            raise ValueError('Output hash mismatch')
        frame = pd.read_csv(path,keep_default_na=False,low_memory=False)
        assert frame.unit_id.is_unique
        assert set(frame.grid_version) == {summary['grid_version']}
        assert (frame.outcome=='UNKNOWN').all()
        assert (frame.binary_label=='').all() and (frame.split=='').all()
        assert not frame.training_ready.any()
        complete = np.ones(len(frame),dtype=bool)
        for band in BANDS:
            coverage = frame[band+'_valid_area_fraction'].astype(float)
            assert coverage.between(0,1).all()
            good = coverage > 0
            for stat in ['mean','min','max']:
                values = pd.to_numeric(frame.loc[good,band+'_'+stat])
                assert np.isfinite(values).all()
                assert (frame.loc[~good,band+'_'+stat]=='').all()
            assert (frame.loc[good,band+'_min'].astype(float) <= frame.loc[good,band+'_mean'].astype(float)+1e-8).all()
            assert (frame.loc[good,band+'_mean'].astype(float) <= frame.loc[good,band+'_max'].astype(float)+1e-8).all()
            complete &= coverage >= .95
        assert (complete==frame.static_coverage_at_least_95pct).all()
        for col in ['polygon_relation_count','point_coordinate_relation_count','review_relation_count']:
            assert col in summary['excluded_predictor_columns']
            assert (frame[col]>=0).all()
        assert int(frame.static_coverage_at_least_95pct.sum()) == summary['coverage_at_least_95pct_rows']
        assert len(frame) == summary['fixed_unit_rows']
        frames[scope], summaries[scope] = frame, summary
    assert set(frames['national'].unit_id)==set(grid.unit_id)
    identity_columns = ['grid_version','x_min_utm48','y_min_utm48','size_m','fully_inside_research_boundary']
    pd.testing.assert_frame_equal(frames['national'].set_index('unit_id')[identity_columns].sort_index(),
                                  grid.set_index('unit_id')[identity_columns].sort_index())
    relation_files = ['polygon_cell_relations.csv','point_coordinate_cell_relations.csv','existing_review_cell_links.csv']
    for name,column in zip(relation_files,['polygon_relation_count','point_coordinate_relation_count','review_relation_count']):
        source = pd.read_csv(base/'assessment_grid'/name,keep_default_na=False)
        expected = source.groupby('unit_id').size().reindex(frames['national'].unit_id,fill_value=0).to_numpy()
        assert np.array_equal(expected,frames['national'][column].to_numpy())
    text_frames = {scope:pd.read_csv(base/('grid_static_features_'+scope)/'fixed_unit_static_features.csv',
                                  dtype=str,keep_default_na=False).set_index('unit_id')
                   for scope in frames}
    pd.testing.assert_frame_equal(text_frames['evidence'].sort_index(),
        text_frames['national'].loc[text_frames['evidence'].index].sort_index())
    # Each source path is hashed once, even if used by both extraction scopes.
    hashes = {}
    for summary in summaries.values():
        for path,digest in summary['source_sha256'].items():
            assert hashes.setdefault(path,digest)==digest
    for path,digest in hashes.items():
        assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest,path
    sample = frames['national'].sample(n=20,random_state=42)
    with ExitStack() as stack:
        terrain = [stack.enter_context(rasterio.open(p)) for p in sorted((ROOT/'data/rasters').glob('vietnam_terrain-*.tif'))]
        soil = [stack.enter_context(rasterio.open(ROOT/'data/rasters/vietnam_soil.tif'))]
        for _,row in sample.iterrows():
            geom = box(row.x_min_utm48,row.y_min_utm48,row.x_min_utm48+1000,row.y_min_utm48+1000)
            for band in BANDS:
                stats = zonal(geom,terrain if band in BANDS[:2] else soil,band)
                for stat,value in stats.items():
                    actual = row[band+'_'+stat]
                    assert (actual=='' if value is None else np.isclose(float(actual),value,rtol=1e-9,atol=1e-9))
    qa = {'national_rows':len(frames['national']),'evidence_rows':len(frames['evidence']),
        'national_ids_match_grid':True,'evidence_subset_identical_to_national':True,
        'all_source_and_output_hashes_verified':True,'all_coverage_ranges_and_missing_values_valid':True,
        'labels_splits_blank_outcomes_unknown':True,'relation_counts_excluded_from_predictors':True,
        'grid_coordinates_match_source':True,'relation_counts_match_sources':True,
        'independent_polygon_pixel_intersection_crosscheck_cells':len(sample),
        'verifier_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (ROOT/'GRID_FEATURES_QA.json').write_text(json.dumps(qa,indent=2),encoding='utf-8')
    print(json.dumps(qa,indent=2))


if __name__ == '__main__':
    main()
