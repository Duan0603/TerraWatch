import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from collect_case_followup_sources import document_soup
from verify_public_event_cases import date_overlap, dms, kmz_points
import verify_public_event_cases as verifier


class PublicCaseVerificationTests(unittest.TestCase):
    def test_kmz_uses_point_not_camera_or_imagery_timestamp(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'source.kmz'
            kml = '''<kml xmlns="http://www.opengis.net/kml/2.2"><Placemark>
              <LookAt><latitude>20</latitude><longitude>100</longitude>
              <TimeStamp><when>2022-01-15</when></TimeStamp></LookAt>
              <Point><coordinates>106.64,16.72,0</coordinates></Point>
              </Placemark></kml>'''
            with zipfile.ZipFile(path, 'w') as archive:
                archive.writestr('doc.kml', kml)
            self.assertEqual(kmz_points(path), (106.64, 16.72))

    def test_camera_only_kmz_rejected_as_event_location(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'source.kmz'
            with zipfile.ZipFile(path, 'w') as archive:
                archive.writestr('doc.kml', '<kml xmlns="http://www.opengis.net/kml/2.2"><Placemark><LookAt><latitude>20</latitude><longitude>100</longitude></LookAt></Placemark></kml>')
            with self.assertRaisesRegex(ValueError, 'reference pin'):
                kmz_points(path)

    def test_explicit_dms_conversion_not_degree_decimal_confusion(self):
        self.assertAlmostEqual(dms('16:43:19.89 N'), 16.72219166666667)
        self.assertAlmostEqual(dms('106:38:26.87 E'), 106.64079722222222)
        with self.assertRaises(ValueError):
            dms('16:99:0 N')

    def test_missing_or_adjacent_dates_not_overlap(self):
        self.assertFalse(date_overlap('2017-10-12', '2017-10-12', '2017-10-10', '2017-10-11'))
        self.assertFalse(date_overlap('2020-10-18', '2020-10-18', '', ''))
        self.assertTrue(date_overlap('2020-11-06', '2020-11-07', '2020-11-06', '2020-11-06'))

    def test_article_inside_aspnet_form_is_retained(self):
        soup = document_soup(b'<html><form><article>Reported landslide evidence</article><script>unrelated()</script></form></html>')
        self.assertEqual(soup.get_text(' ', strip=True), 'Reported landslide evidence')

    def test_unpinned_stale_source_rejected_even_with_self_declared_digest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = dict(source_id='stale', status='RETRIEVED', kind='NEWS',
                          path='raw/stale.html', text_path='raw/stale.txt', sha256='self-declared')
            manifest = dict(sources=[source], source_sha256={})
            with patch.multiple(verifier, ROOT=root, RAW=root / 'raw'):
                with self.assertRaisesRegex(ValueError, 'outside validated closure'):
                    verifier.validate_followup_sources(manifest)


if __name__ == '__main__':
    unittest.main()
