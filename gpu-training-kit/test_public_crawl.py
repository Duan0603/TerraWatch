import json
import unittest
from unittest.mock import patch,MagicMock
from protego import Protego
from crawl_public_events import extract,normalize,allowed,get_public,valid_robots_payload


class PublicCrawlTests(unittest.TestCase):
    def test_normalize_removes_tracking_but_preserves_semantic_query(self):
        self.assertEqual(normalize('http://www.example.org/a?id=7&utm_source=x#part'),'https://www.example.org/a?id=7')
        self.assertTrue(allowed('https://www.example.org/a',['example.org']))
        self.assertFalse(allowed('https://example.org.evil.test/a',['example.org']))
        self.assertFalse(allowed('https://user:password@example.org/a',['example.org']))

    def test_publication_and_historic_event_mentions_are_not_event_labels(self):
        value={'@type':'NewsArticle','headline':'Sạt lở','datePublished':'2025-09-13T17:00:00+07:00',
               'articleBody':'Ngày 10/9/2024 có sự kiện cũ. Ngày 13/9/2025 ghi nhận sự kiện khác. '+'Nội dung. '*15}
        result=extract(('<script type="application/ld+json">'+json.dumps(value)+'</script>').encode(),'https://example.org/a')
        self.assertEqual(result['published_at_raw'],value['datePublished'])
        self.assertIn('10/9/2024',result['date_like_strings_not_event_dates'])
        self.assertNotIn('occurrence_date',result)
        self.assertNotIn('binary_label',result)

    def test_empty_video_body_does_not_fall_back_to_related_article(self):
        payload=b'<meta property="article:published_time" content="2024-05-06"><div itemprop="articleBody"><video></video></div><article>'+b'unrelated news '*30+b'</article>'
        result=extract(payload,'https://example.org/a')
        self.assertEqual(result['body_text'],'')

    def test_listing_cards_are_not_article_body(self):
        result=extract(b'<article>'+b'news card '*30+b'</article>','https://example.org/tu-khoa/sat-lo-tag1.html')
        self.assertEqual(result['body_text'],'')
        self.assertEqual(result['title_screening_heuristic'],'LISTING_NOT_EVENT_ARTICLE')

    def test_warning_is_a_screening_category_and_entities_are_decoded(self):
        result=extract('<meta property="og:title" content="Cảnh b&#225;o sạt lở"><article>'.encode()+b'text '*40+b'</article>','https://example.org/a')
        self.assertEqual(result['title_screening_heuristic'],'WARNING_OR_PREPAREDNESS_NOT_EVENT')

    def test_robots_longest_rule_and_wildcard_are_respected(self):
        parser=Protego.parse('User-agent: *\nAllow: /\nDisallow: /private/*\n')
        self.assertFalse(parser.can_fetch('https://example.org/private/a','GeoSentryResearchBot'))
        self.assertTrue(parser.can_fetch('https://example.org/public/a','GeoSentryResearchBot'))

    def test_redirect_policy_denies_before_requesting_target(self):
        cfg={'allowed_domains':['example.org'],'user_agent':'test','max_body_bytes':1000}
        response=MagicMock();response.is_redirect=True;response.headers={'Location':'/denied'}
        session=MagicMock();session.get.return_value.__enter__.return_value=response
        with patch('crawl_public_events.requests.Session') as factory:
            factory.return_value.__enter__.return_value=session
            with self.assertRaises(ValueError):get_public('https://example.org/a',cfg,redirect_guard=lambda u:False)
            self.assertEqual(session.get.call_count,1)

    def test_cross_origin_redirect_is_not_followed_even_to_allowed_domain(self):
        cfg={'allowed_domains':['example.org','other.org'],'user_agent':'test','max_body_bytes':1000}
        response=MagicMock();response.is_redirect=True;response.headers={'Location':'https://other.org/path'}
        session=MagicMock();session.get.return_value.__enter__.return_value=response
        with patch('crawl_public_events.requests.Session') as factory:
            factory.return_value.__enter__.return_value=session
            with self.assertRaises(ValueError):get_public('https://example.org/a',cfg,redirect_guard=lambda u:True)
            self.assertEqual(session.get.call_count,1)

    def test_invalid_robots_payloads_fail_closed(self):
        for value in [b'\xef\xbb\xbf<html>Error</html>',b'{"error": "failed"}',b'Service temporarily unavailable']:
            self.assertFalse(valid_robots_payload(value))
        self.assertTrue(valid_robots_payload(b'\xef\xbb\xbfUser-agent: *\nDisallow: /private'))

    def test_lead_is_kept_separate_from_publication_and_body(self):
        result=extract('<div class="detail-sapo">Xảy ra ngày 12/10, lúc 1 giờ.</div><div class="detail-content">'.encode()+b'body '*30+b'</div>','https://example.org/a')
        self.assertIn('12/10',result['lead_text'])
        self.assertNotIn('12/10',result['body_text'])


if __name__=='__main__':unittest.main()
