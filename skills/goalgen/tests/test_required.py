"""Probe the shipped CLI against disposable copies of the same schema."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = Path('scripts/validate_data.py')


class RequiredTests(unittest.TestCase):
    def test_required(self):
        cases = [
            ('unchanged', None, 0, 'GREEN — 数据层全部通过'),
            ('threshold-no-longer-required', lambda item: item['required'].remove('threshold'),
             1, '必填三元组缺 threshold'),
            ('required-is-not-an-array',
             lambda item: item.update(required='criterion verifier threshold'),
             1, '必填三元组缺 threshold'),
            ('required-reordered', lambda item: item['required'].reverse(),
             0, 'GREEN — 数据层全部通过'),
            ('existing-missing-property-guard', lambda item: item['properties'].pop('threshold'),
             1, 'items 缺三元组 threshold'),
        ]
        for name, change, expected_exit, expected_text in cases:
            with self.subTest(case=name), tempfile.TemporaryDirectory() as directory:
                tree = Path(directory)
                shutil.copytree(ROOT / 'data', tree / 'data')
                (tree / CLI).parent.mkdir()
                shutil.copy2(ROOT / CLI, tree / CLI)
                if change is not None:
                    schema = tree / 'data/goal-schema.json'
                    data = json.loads(schema.read_text(encoding='utf-8'))
                    change(data['properties']['acceptance_criteria']['items'])
                    schema.write_text(json.dumps(data, ensure_ascii=False) + '\n', encoding='utf-8')
                run = subprocess.run([sys.executable, '-I', '-B', str(CLI)], cwd=tree,
                                     capture_output=True, encoding='utf-8', timeout=10)
                self.assertEqual(run.returncode, expected_exit, run.stdout + run.stderr)
                self.assertIn(expected_text, run.stdout)


if __name__ == '__main__':
    unittest.main()
