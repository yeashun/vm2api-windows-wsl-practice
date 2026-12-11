import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from runtime import patch_web
from monitor import recent_summary

class WebPatchTests(unittest.TestCase):
    def fixture(self,root):
        (root/'assets').mkdir()
        (root/'index.html').write_text('<script src="/assets/index-base.js"></script>')
        (root/'assets/index-base.js').write_text('import("./overview-base.js");import("./users-page.js");import("./users-icon.js")')
        (root/'assets/overview-base.js').write_text('let e=r(j()),t=r(re()),n=ie(`1h`),a=r(i(n));export{}')
        (root/'assets/users-page.js').write_text('const roles={admin:`管理员`,super:`运维`,user:`租户`};',encoding='utf-8')
        (root/'assets/users-icon.js').write_text('export const icon="users"')
    def test_patched_entry_preserves_old_cached_assets_and_points_to_new_chunks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.fixture(root)
            result=patch_web(root)
            entry=(root/'assets'/result['entry']).read_text()
            self.assertIn(result['entry'],(root/'index.html').read_text())
            self.assertIn('overview-practice-',entry)
            self.assertIn('users-practice-',entry)
            self.assertIn('users-icon.js',entry)
            self.assertTrue((root/'assets/index-base.js').is_file())
    def test_unrecognized_bundle_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.fixture(root)
            (root/'assets/overview-base.js').write_text('unsupported new version')
            with self.assertRaises(ValueError):patch_web(root)

class MonitoringTests(unittest.TestCase):
    def test_idle_is_not_reported_as_one_hundred_percent_success(self):
        self.assertIsNone(recent_summary([])['error_rate'])
    def test_provider_and_local_failures_remain_distinguishable(self):
        result=recent_summary([dict(status=200),dict(status=503,error_code='server_is_overloaded'),dict(status=400,error_code='refusal_guard')])
        self.assertEqual(result['requests'],3)
        self.assertEqual(result['errors'],2)
        self.assertEqual(result['error_codes'],{'server_is_overloaded':1,'refusal_guard':1})

if __name__=='__main__':unittest.main()
