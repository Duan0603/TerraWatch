import unittest
from fetch_label_sources import PageText, access_urls, source_access_row


class SourceAccessTests(unittest.TestCase):
    def test_missing_source_is_recorded_without_inventing_verified_content(self):
        row = source_access_row('reports',{'objectid':9}, {})
        self.assertEqual(row['access_status'],'MISSING_SOURCE_URL')
        self.assertFalse(row['content_verified'])

    def test_old_vietnamnet_alias_is_only_an_access_candidate(self):
        urls = access_urls('http://english.vietnamnet.vn/fms/society/163787/two-dead--five-missing-in-landslide-in-nghe-an.html')
        self.assertEqual(urls[0],'https://vietnamnet.vn/en/two-dead-five-missing-in-landslide-in-nghe-an-E163787.html')
        self.assertEqual(len(urls),2)

    def test_unwrap_google_without_sending_tracking_query_to_publisher(self):
        urls = access_urls('https://www.google.com/url?url=http%3A%2F%2Fexample.org%2Farticle&usg=tracker')
        self.assertEqual(urls,['https://example.org/article'])

    def test_script_text_is_not_article_evidence(self):
        parser = PageText()
        parser.feed('<title>Headline</title><script>event_time="12:00"</script><p>around 4 a.m.</p>')
        self.assertNotIn('12:00',''.join(parser.lines))
        self.assertIn('around 4 a.m.',''.join(parser.lines))


if __name__ == '__main__':
    unittest.main()
