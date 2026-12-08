import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import sync_portal
from build_daily_page import build_daily_page


class PartialReviewPublishTests(unittest.TestCase):
    def test_explicit_flag_uses_partial_source_without_full_bundle_fallback(self):
        from test_sync_portal import _run_main, _StubRun

        stub = _StubRun()
        with tempfile.TemporaryDirectory() as td, \
             patch.object(sync_portal, 'PORTAL', Path(td)), \
             patch.object(sync_portal, 'load_partial_review_index_fields',
                          return_value={'date': '2026-12-07',
                                        'publication_status': 'partial_review'}) as load:
            code, output = _run_main(
                ['--date', '2026-12-07', '--allow-incomplete-review'], stub)
        self.assertEqual(code, 0, output)
        load.assert_called_once_with('2026-12-07')
        self.assertNotIn('review_index_fields', stub.scripts())

    def snapshot(self, root, **changes):
        payload = {
            'schema': 'node_snapshot.v2', 'date': '2026-12-07',
            'slot': 'close', 'stage': 'sealed',
            'fields': {
                'emotion': {'value': 28.587176, 'status': 'ok',
                            'data_as_of': '2026-12-07T15:00:00+08:00'},
                'sh_index_pct': {'value': '-0.50%', 'status': 'ok',
                                 'data_as_of': '2026-12-07T15:09:00+08:00'},
                'limit_up_count': {'value': 51, 'status': 'ok',
                                   'data_as_of': '2026-12-07T15:00:00+08:00'},
            },
        }
        payload.update(changes)
        path = root / 'artifacts/node-snapshots/2026/2026-12-07/close.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload))
        return path

    def test_missing_value_stays_empty_and_publication_is_explicit(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self.snapshot(root)
            with patch.object(sync_portal, 'MARKET_WATCH_ROOT', root):
                index = sync_portal.load_partial_review_index_fields('2026-12-07')
            self.assertEqual(index['情绪值'], 28.587176)
            self.assertIsNone(index['最高板'])
            page = build_daily_page(index, day='2026-12-07', data_date='2026-12-07')
            self.assertIn('补记 · 复盘未封存', page)
            self.assertIn('指标来自封存市场节点', page)
            self.assertIn('<b>—</b>', page)
            self.assertNotIn('指标来自封存复盘原件', page)

    def test_wrong_date_and_provisional_source_are_rejected(self):
        for change in [{'date': '2026-12-08'}, {'stage': 'provisional'},
                       {'schema': 'unknown'}, {'slot': 'morning'}]:
            with self.subTest(change=change), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                self.snapshot(root, **change)
                with patch.object(sync_portal, 'MARKET_WATCH_ROOT', root):
                    with self.assertRaises(ValueError):
                        sync_portal.load_partial_review_index_fields('2026-12-07')

    def test_wrong_day_field_is_omitted_instead_of_relabelled(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = self.snapshot(root)
            payload = json.loads(path.read_text())
            payload['fields']['emotion']['data_as_of'] = '2026-12-08T15:00:00+08:00'
            path.write_text(json.dumps(payload))
            with patch.object(sync_portal, 'MARKET_WATCH_ROOT', root):
                index = sync_portal.load_partial_review_index_fields('2026-12-07')
            self.assertIsNone(index['情绪值'])
            self.assertEqual(index['涨停家数'], 51)


if __name__ == '__main__':
    unittest.main()
