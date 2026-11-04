"""Clock and lineage regressions for local-day candidate input construction."""
import unittest

import pandas as pd

from prepare_next24h_windows import clocks, expand_windows


class LocalDayTests(unittest.TestCase):
    def test_midnight_vietnam_is_previous_day_17z(self):
        issue, hours = clocks('2018-11-18')
        self.assertEqual(issue, pd.Timestamp('2018-11-17T17:00:00Z'))
        self.assertEqual(hours[0], pd.Timestamp('2018-11-10T17:00:00Z'))
        self.assertEqual(hours[-1], pd.Timestamp('2018-11-17T16:00:00Z'))

    def test_no_hour_crosses_issue_and_target_is_24h(self):
        for day in ['2007-07-01', '2018-01-01', '2020-03-01']:
            issue, hours = clocks(day)
            self.assertEqual(len(hours), 168)
            self.assertEqual(len(set(hours)), 168)
            self.assertTrue(((hours+pd.Timedelta(hours=1)) <= issue).all())
            self.assertEqual(hours[-1]+pd.Timedelta(hours=1), issue)
            end = issue+pd.Timedelta(hours=24)
            self.assertEqual((end-issue).total_seconds(), 86400)
            self.assertEqual(end.tz_convert('Asia/Ho_Chi_Minh').hour, 0)

    def test_leap_day_history(self):
        issue, hours = clocks('2020-03-01')
        self.assertEqual(issue, pd.Timestamp('2020-02-29T17:00:00Z'))
        self.assertEqual(hours[0], pd.Timestamp('2020-02-22T17:00:00Z'))

    def test_overlap_deduplicates_candidates_preserves_both_parents(self):
        old = pd.DataFrame([
            dict(window_id='a', unit_id='u', association_date_start='2018-08-01', association_date_end_inclusive='2018-08-03'),
            dict(window_id='b', unit_id='u', association_date_start='2018-08-02', association_date_end_inclusive='2018-08-02')])
        plan, links = expand_windows(old)
        self.assertEqual(len(plan), 3)
        self.assertEqual(len(links), 4)
        middle = plan.loc[plan.target_local_date == '2018-08-02', 'sample_id'].iloc[0]
        self.assertEqual(set(links.loc[links.sample_id == middle, 'parent_research_window_id']), {'a', 'b'})
        reverse, _ = expand_windows(old.iloc[::-1])
        self.assertEqual(plan.to_dict('records'), reverse.to_dict('records'))

    def test_multiple_days_do_not_create_labels(self):
        old = pd.DataFrame([dict(window_id='a', unit_id='u', association_date_start='2018-08-01', association_date_end_inclusive='2018-08-06')])
        plan, links = expand_windows(old)
        self.assertEqual(len(plan), 6)
        self.assertFalse(any('label' in col for col in plan.columns))
        self.assertEqual(set(links.parent_research_window_id), {'a'})

    def test_reversed_dates_rejected(self):
        old = pd.DataFrame([dict(window_id='a', unit_id='u', association_date_start='2018-08-06', association_date_end_inclusive='2018-08-01')])
        with self.assertRaises(ValueError):
            expand_windows(old)


if __name__ == '__main__':
    unittest.main()
