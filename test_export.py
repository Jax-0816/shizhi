import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import daily


class ExportTests(unittest.TestCase):
    def issue(self):
        return {'updated': '2026-12-22 08:17', 'missing': [], 'items': [
            {'title': '科学新发现', 'category': '科学趣闻', 'source': '测试',
             'url': 'https://example.com/article?id=1', 'date': '2026-12-22',
             'kind': '媒体线索', 'fact': '观察结果', 'why': '推荐理由', 'angle': '拍摄思路'}]}

    def test_published_json_matches_embedded_issue_and_has_versioned_identity(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            shutil.copytree(daily.ROOT / 'site', root / 'site')
            with patch.object(daily, 'ROOT', root):
                daily.render(self.issue())
            self.assertTrue((root / 'dist/issue.json').exists())
            data = json.loads((root / 'dist/issue.json').read_text())
            self.assertEqual(data['schemaVersion'], 1)
            self.assertEqual(data['updatedAt'], '2026-12-22T08:17:00+08:00')
            self.assertTrue(data['items'][0]['id'])
            self.assertEqual(data['items'][0]['script'], '')
            self.assertIn(json.dumps(data, ensure_ascii=False).replace('<', r'\u003c'),
                          (root / 'dist/index.html').read_text())

    def test_identity_survives_title_and_date_changes_but_distinguishes_query_articles(self):
        item = self.issue()['items'][0]
        self.assertEqual(daily.item_id(item), daily.item_id(item | {'title': '改标题', 'date': '2026-12-23'}))
        self.assertNotEqual(daily.item_id(item), daily.item_id(item | {'url': 'https://example.com/article?id=2'}))
        self.assertEqual(daily.item_id(item), daily.item_id(item | {'url': item['url'] + '&utm_source=test'}))
        self.assertEqual(daily.item_id(item | {'id': 'evergreen-01'}), 'evergreen-01')

    def test_all_evergreen_ids_are_explicit_and_unique(self):
        ids = [item.get('id') for item in daily.TOPICS['evergreen']]
        self.assertTrue(all(ids))
        self.assertEqual(len(ids), len(set(ids)))

if __name__ == '__main__':
    unittest.main()
