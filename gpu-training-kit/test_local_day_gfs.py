import copy
import unittest

import pandas as pd

from join_local_day_gfs import verify_signed_intervals
from fetch_local_day_gfs import LEADS, COEFFICIENTS


def example():
    run = pd.Timestamp('2018-11-17T06:00:00Z')
    return {'target_start_utc': '2018-11-17T17:00:00Z',
        'target_end_utc': '2018-11-18T17:00:00Z', 'terms': [
            {'accumulation_start_utc': (run+pd.Timedelta(hours=lead-((lead-1) % 6+1))).isoformat(),
             'accumulation_end_utc': (run+pd.Timedelta(hours=lead)).isoformat(), 'coefficient': coefficient}
            for lead, coefficient in zip(LEADS, COEFFICIENTS)]}


class AccumulationTests(unittest.TestCase):
    def test_six_terms_cover_exact_24_hours(self):
        self.assertTrue(verify_signed_intervals(example()))

    def test_summing_accumulations_would_double_count(self):
        row = example()
        row['terms'][0]['coefficient'] = 1
        with self.assertRaises(ValueError):
            verify_signed_intervals(row)

    def test_missing_remainder_rejected(self):
        row = example()
        row['terms'].pop()
        with self.assertRaises(ValueError):
            verify_signed_intervals(row)

    def test_duplicate_block_rejected(self):
        row = example()
        row['terms'].append(copy.deepcopy(row['terms'][2]))
        with self.assertRaises(ValueError):
            verify_signed_intervals(row)

    def test_wrong_start_hour_rejected(self):
        row = example()
        row['target_start_utc'] = '2018-11-17T18:00:00Z'
        row['target_end_utc'] = '2018-11-18T18:00:00Z'
        with self.assertRaises(ValueError):
            verify_signed_intervals(row)


if __name__ == '__main__':
    unittest.main()
