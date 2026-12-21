import json
import os
import unittest
from unittest.mock import patch
from datetime import datetime, timedelta
from tempfile import TemporaryDirectory
from pathlib import Path
from contextlib import redirect_stdout
from io import StringIO

import daily
import notify

NOW = datetime(2026, 11, 9, 8, 0, tzinfo=daily.CST)
SAMPLE = b"""<rss><channel><item><title>Introducing GPT-News</title>
<link>https://example.com/news</link><pubDate>Sun, 08 Nov 2026 16:10:00 GMT</pubDate>
<description>&lt;b&gt;New feature&lt;/b&gt;</description></item></channel></rss>"""


class DigestTests(unittest.TestCase):
    def setUp(self):
        self.rows = list(daily.read_feed(SAMPLE, 'Example', True, NOW))

    def test_dates_markup_and_links(self):
        self.assertEqual(self.rows[0]['date'], '2026-11-09')
        self.assertEqual(self.rows[0]['fact'], 'New feature')
        for days in (-1, 9):
            self.assertFalse(list(daily.read_feed(SAMPLE,'Example', True,NOW + timedelta(days=days))))
        unsafe = SAMPLE.replace(b'https://', b'javascript:')
        self.assertFalse(list(daily.read_feed(unsafe, 'Test', False, NOW)))

    def test_dedup_and_rotation(self):
        row = self.rows[0]
        other = row | {'url':'https://example.org/news', 'score':0}
        self.assertEqual(list(daily.distinct([other,row,row])), [row])
        issue = daily.select([row],NOW.date())
        self.assertEqual(len(issue),len(set(x['url'] for x in issue)))
        self.assertNotEqual(issue[1], daily.select([row], (NOW+timedelta(days=1)).date())[1])

    def test_failure_preserves_current_page(self):
        with TemporaryDirectory() as tmp, patch.object(daily, 'ROOT', Path(tmp)), patch.object(daily, 'collect', return_value=None):
            out = Path(tmp)/'dist/index.html'
            out.parent.mkdir()
            out.write_text('old')
            with self.assertRaises(SystemExit):
                daily.build()
            self.assertEqual(out.read_text(),'old')

    def test_partial_failure_and_escaping(self):
        with TemporaryDirectory() as tmp, patch.object(daily, 'ROOT', Path(tmp)), redirect_stdout(StringIO()):
            (Path(tmp)/'site').symlink_to(Path(__file__).parent.resolve()/'site',target_is_directory=True)
            row = self.rows[0] | {'title':'</script><script>alert(1)</script>'}
            with patch.object(daily,'collect',side_effect=lambda f,n:[row] if f==daily.FEEDS[0] else None):
                daily.build()
            data=json.loads((Path(tmp)/'issue.json').read_text())
            self.assertEqual(len(data['missing']),len(daily.FEEDS)-1)
            self.assertNotIn(row['title'],(Path(tmp)/'dist/index.html').read_text())

    def test_no_webhook(self):
        with patch.dict(os.environ,{},clear=True), patch('urllib.request.urlopen') as post, redirect_stdout(StringIO()):
            notify.send()
            post.assert_not_called()

    def test_notification(self):
        issue={'items':daily.select(self.rows,NOW.date()), 'updated':'2026-11-09 08:17'}
        url='https://example.org/'
        payload=notify.message(issue,url,'demo-key',123)
        self.assertEqual(payload['timestamp'],'123')
        self.assertTrue(payload['sign'])
        self.assertNotIn('demo-key',json.dumps(payload))
        self.assertIn(url,payload['content']['text'])
        self.assertIn(issue['items'][2]['title'],payload['content']['text'])
        self.assertNotIn(issue['items'][3]['title'],payload['content']['text'])
