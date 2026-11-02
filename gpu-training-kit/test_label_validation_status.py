import unittest
from datetime import timedelta
from prepare_label_validation_status import daily_target,pinned_uav_figure_count


class DailyTargetTests(unittest.TestCase):
    def test_missing_or_unpinned_figure_not_reported_downloaded(self):
        source=dict(source_id='khanh2022_fig5',kind='image',status='UNAVAILABLE')
        self.assertEqual(pinned_uav_figure_count(dict(sources=[source],source_sha256={})),0)
        source.update(status='RETRIEVED',path='stale.png',sha256='claimed')
        self.assertEqual(pinned_uav_figure_count(dict(sources=[source],source_sha256={})),0)
        self.assertEqual(pinned_uav_figure_count(dict(sources=[source],source_sha256={'stale.png':'different'})),0)
        self.assertEqual(pinned_uav_figure_count(dict(sources=[source],source_sha256={'stale.png':'claimed'})),1)

    def test_vietnam_midnight_is_previous_utc_date(self):
        start,end=daily_target('2024-09-10')
        self.assertEqual(start.isoformat(),'2024-09-09T17:00:00+00:00')
        self.assertEqual(end.isoformat(),'2024-09-10T17:00:00+00:00')
        self.assertEqual(end-start,timedelta(hours=24))

    def test_both_disputed_doan337_times_are_in_same_target(self):
        start,end=daily_target('2020-10-18')
        self.assertEqual(start.isoformat(),'2020-10-17T17:00:00+00:00')
        for minutes in [65,85]:
            self.assertTrue(start<=start+timedelta(minutes=minutes)<end)

    def test_year_boundary(self):
        start,end=daily_target('2025-01-01')
        self.assertEqual(start.isoformat(),'2024-12-31T17:00:00+00:00')
        self.assertEqual(end-start,timedelta(hours=24))


if __name__=='__main__':unittest.main()
