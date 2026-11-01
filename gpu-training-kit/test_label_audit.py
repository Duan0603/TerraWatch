"""Scientific guardrails for label audit; no GPU or network required."""
import json
import unittest
from audit_labels import ROOT, from_feature, enrich_original, finalize


class LabelAuditTests(unittest.TestCase):
    def row(self, inventory='mapped', accuracy='1km', trigger='rain'):
        row = from_feature({'geometry': {'coordinates': [105, 21]}, 'properties': {
            'objectid': 1, 'event_date': '2017-08-02', 'event_time': '13:30',
            'location_accuracy': accuracy, 'landslide_trigger': trigger,
            'source_link': 'https://example.org/source'}}, inventory)
        row['inside_research_boundary'] = True
        return row

    def test_publication_interval_preserved_without_fabricating_hour(self):
        row = self.row()
        windows = json.loads((ROOT / 'lower_mekong_event_windows.json').read_text())
        enrich_original(row, {'District': 'Mu Chang Chai', 'Year': 2017}, 0, windows)
        finalize(row, '2026-11-01')
        self.assertEqual(row['occurrence_date_end_inclusive'], '2017-08-03')
        self.assertEqual(row['candidate_status'], 'MULTIDAY_EVENT_CANDIDATE')
        self.assertEqual(row['occurrence_timezone'], 'not_documented')
        self.assertFalse(row['forecast_24h_verified_label'])
        self.assertFalse(row['negative_label'])

    def test_coarse_report_not_usable_as_precise_positive(self):
        row = self.row('reports', '25km')
        finalize(row, '2026-11-01')
        self.assertFalse(row['retrospective_candidate'])
        self.assertIn('report_location_too_coarse', row['flags'])

    def test_mining_not_rainfall_label(self):
        row = self.row(trigger='mining')
        finalize(row, '2026-11-01')
        self.assertEqual(row['candidate_status'], 'HOLD_FOR_REVIEW')

    def test_outside_country_held_not_clipped_or_deleted(self):
        row = self.row()
        row['inside_research_boundary'] = False
        finalize(row, '2026-11-01')
        self.assertFalse(row['retrospective_candidate'])
        self.assertEqual(row['longitude'], 105)

    def test_conflicting_catalog_and_publication_dates_held(self):
        row = self.row()
        enrich_original(row, {'District': 'Muong Lat', 'Year': 2018}, 1,
                        {'districts': {'Muong Lat': ['2018-08-27', '2018-09-01']}})
        finalize(row, '2026-11-01')
        self.assertEqual(row['candidate_status'], 'HOLD_FOR_REVIEW')
        self.assertIn('catalog_vs_publication_date_disagreement', row['flags'])

    def test_unknown_district_keeps_year_uncertainty(self):
        row = self.row()
        enrich_original(row, {'District': 'unmapped', 'Year': 2017}, 2, {'districts': {}})
        finalize(row, '2026-11-01')
        self.assertEqual(row['date_span_days_inclusive'], 365)
        self.assertFalse(row['forecast_24h_verified_label'])

    def test_mapped_catalog_day_alone_does_not_prove_daily_occurrence(self):
        row = self.row()
        row['image_before_text'] = '2023-07-17'
        row['image_after_text'] = '2023-09-25'
        finalize(row, '2026-11-01')
        self.assertEqual(row['candidate_status'], 'HOLD_FOR_REVIEW')
        self.assertFalse(row['retrospective_candidate'])

    def test_suspected_duplicate_is_held_without_claiming_verified_duplicate(self):
        row = self.row('reports')
        row['suspected_duplicate_of'] = 'reports:2'
        finalize(row, '2026-11-01')
        self.assertEqual(row['candidate_status'], 'HOLD_FOR_REVIEW')
        self.assertIn('suspected_duplicate_source_record', row['flags'])


if __name__ == '__main__':
    unittest.main()
