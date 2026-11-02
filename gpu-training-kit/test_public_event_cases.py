import json
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

import prepare_public_event_cases as builder


class PublicCasePolicyTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).with_name('public_event_reviews.json')
        self.cases = {r['case_id']: r for r in json.loads(path.read_text(encoding='utf-8'))['cases']}

    def test_shipwreck_metadata_not_assigned_to_landslide(self):
        case = self.cases['news_tak_doan_202011']
        self.assertEqual(case['reported_clock'], '')
        self.assertEqual(case['date_start'], '2020-11-06')
        self.assertEqual(case['date_end'], '2020-11-07')
        self.assertNotIn('latitude', case)
        self.assertTrue(all('17 giờ 30' not in cue for _, cue in case['cues']))

    def test_one_cao_bang_article_has_four_related_cases(self):
        cases = [r for r in self.cases.values() if r['group'] == 'cao_bang_shared_report_20240909']
        self.assertEqual(len(cases), 4)
        self.assertEqual(len({r['article_id'] for r in cases}), 1)
        self.assertTrue(all('SOURCE_DISTRICT_NAME_INCONSISTENCY' in r['flags'] for r in cases))

    def test_historic_disaster_separate_from_new_road_failures(self):
        historic = self.cases['news_lang_nu_20240910']
        roads = self.cases['news_phuc_khanh_roads_202509']
        self.assertEqual(historic['date_start'], '2024-09-10')
        self.assertEqual(roads['date_start'], '2025-09-12')
        self.assertNotEqual(historic['group'], roads['group'])

    def test_rescue_clock_not_occurrence_clock(self):
        case = self.cases['news_phu_cuong_20171012']
        self.assertEqual(case['reported_clock'], '1h sáng')
        self.assertTrue(any(kind == 'lead' for kind, _ in case['cues']))

    def test_stale_article_outside_current_manifest_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            raw, out = root / 'raw', root / 'out'
            raw.mkdir()
            out.mkdir()
            manifest = raw / 'run_manifest.json'
            manifest.write_text('{"pages": []}', encoding='utf-8')
            (out / 'article_candidates.csv').write_text('article_id\n', encoding='utf-8')
            summary = dict(source_sha256={'raw/run_manifest.json': builder.sha(manifest)},
                           output_sha256=builder.sha(out / 'article_candidates.csv'))
            (out / 'summary.json').write_text(json.dumps(summary), encoding='utf-8')
            case = next(iter(self.cases.values()))
            (root / 'public_event_reviews.json').write_text(json.dumps({'cases': [case]}), encoding='utf-8')
            (raw / (case['article_id'] + '.json')).write_text('{}', encoding='utf-8')
            with patch.multiple(builder, ROOT=root, RAW=raw, OUT=out):
                with self.assertRaisesRegex(ValueError, 'outside validated crawl closure'):
                    builder.build()


if __name__ == '__main__':
    unittest.main()
