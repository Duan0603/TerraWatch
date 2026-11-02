import unittest
import numpy as np
from shapely.geometry import box,mapping
from prepare_observation_review import selection_limits,side_for_time,select_candidates,classification_stats,cell_bounds
from prepare_label_review_cases import proposed_local_day


class ObservationReviewTests(unittest.TestCase):
    def test_conservative_bracket_contains_local_and_utc_calendar_days(self):
        before,after=selection_limits('2018-11-18','2018-11-18')
        self.assertEqual(before.isoformat(),'2018-11-17T17:00:00+00:00')
        self.assertEqual(after.isoformat(),'2018-11-19T00:00:00+00:00')
        self.assertIsNone(side_for_time('2018-11-18T03:00:00Z',before,after))
        self.assertEqual(side_for_time('2018-11-19T00:00:00Z',before,after),'after')

    def test_no_catalog_items_is_not_an_absence_label(self):
        before,after=selection_limits('2018-11-18','2018-11-18')
        self.assertEqual(select_candidates([],box(0,0,1,1),before,after),[])

    def test_candidate_selection_excludes_inside_window_and_outside_geometry(self):
        before,after=selection_limits('2018-11-18','2018-11-18')
        items=[{'id':str(i),'properties':{'datetime':day},'geometry':mapping(box(*bounds))}
            for i,(day,bounds) in enumerate([
                ('2018-11-17T10:00:00Z',(0,0,1,1)),('2018-11-18T10:00:00Z',(0,0,1,1)),
                ('2018-11-19T10:00:00Z',(2,2,3,3)),('2018-11-20T10:00:00Z',(0,0,1,1))])]
        result=select_candidates(items,box(0,0,1,1),before,after)
        self.assertEqual([(side,item['id']) for side,item in result],[('before','0'),('after','3')])

    def test_cloud_shadow_unclassified_dark_missing_are_not_visible(self):
        stats=classification_stats(np.array([[0,1,2,3,4,5,6,7,8,9,10,11]],dtype=np.uint8))
        self.assertAlmostEqual(stats['visible_surface_fraction'],3/12)
        self.assertAlmostEqual(stats['visible_land_fraction'],2/12)
        self.assertAlmostEqual(stats['cloud_shadow_fraction'],4/12)
        self.assertAlmostEqual(stats['valid_scl_fraction'],11/12)
        self.assertAlmostEqual(stats['other_or_missing_fraction'],5/12)

    def test_fixed_unit_parser_preserves_one_km_extent(self):
        self.assertEqual(cell_bounds('UTM48N_1km_353000_2511000'),(353000,2511000,354000,2512000))
        with self.assertRaises(ValueError):cell_bounds('UTM48N_1km_353001_2511000')

    def test_proposed_local_day_is_full_24h_and_precedes_morning_report(self):
        start,end=proposed_local_day('2016-12-20')
        self.assertEqual(start,'2016-12-19T17:00:00+00:00')
        self.assertEqual(end,'2016-12-20T17:00:00+00:00')


if __name__=='__main__':unittest.main()
