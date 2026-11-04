import unittest

from prepare_label_decisions import source_positive


class SourceRuleTests(unittest.TestCase):
    def record(self):
        return {'inventory': 'mapped', 'flags': '', 'occurrence_date_start': '2018-08-03',
                'occurrence_date_end_inclusive': '2018-08-03'}

    def test_single_day_mapped_is_source_evidence_only(self):
        self.assertTrue(source_positive(self.record(), '2018-08-03'))

    def test_latest_day_of_multiday_window_is_not_promoted(self):
        row = self.record()
        row['occurrence_date_start'] = '2018-08-01'
        self.assertFalse(source_positive(row, '2018-08-03'))

    def test_other_day_not_positive(self):
        self.assertFalse(source_positive(self.record(), '2018-08-04'))

    def test_report_and_supplement_not_automatic_mapped_labels(self):
        for inventory in ['reports', 'original_supplement']:
            row = self.record()
            row['inventory'] = inventory
            self.assertFalse(source_positive(row, '2018-08-03'))

    def test_flagged_source_held(self):
        row = self.record()
        row['flags'] = 'suspected_duplicate'
        self.assertFalse(source_positive(row, '2018-08-03'))


if __name__ == '__main__':
    unittest.main()
