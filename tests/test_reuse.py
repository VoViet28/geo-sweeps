"""Offline checks for new-project configuration and the Linux example worker."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.gha_orchestrator.config import load_config


class ReuseTests(unittest.TestCase):
    def test_custom_repos(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / 'repos.json').write_text(json.dumps([{'owner': 'example-team', 'repo': 'compute'}]))
            out = subprocess.run([sys.executable, str(ROOT / 'new_run.py'), '--dir', str(p / 'run'),
                '--tag', 'offline-example', '--worker', str(ROOT / 'examples/task_worker.py'),
                '--jobs', str(ROOT / 'examples/jobs.json'), '--repos', str(p / 'repos.json'),
                '--parallel', '4'], capture_output=True, text=True)
            self.assertEqual(out.returncode, 0, out.stderr)
            cfg = load_config(p / 'run/config.json')
            self.assertEqual(cfg.enabled_repos[0].owner, 'example-team')
            self.assertEqual(cfg.enabled_repos[0].repo, 'compute')
            self.assertEqual(cfg.enabled_repos[0].max_parallel, 4)
            self.assertFalse(cfg.encryption.auto_discover_git_key)

    @unittest.skipUnless(hasattr(os, 'sched_setaffinity'), 'Linux worker needs CPU affinity')
    def test_worker_results_and_timeout(self):
        for budget, code, expected in [(3, "print('ok')", 0),
                                       (0.1, 'import time; time.sleep(5)', 1)]:
            with self.subTest(budget=budget), tempfile.TemporaryDirectory() as tmp:
                p = Path(tmp)
                plan = {'jobs': {'b0': {'solver_budget_s': budget, 'params': {
                    'commands': [[sys.executable, '-c', code]]}}}}
                (p / 'shard_plan.json').write_text(json.dumps(plan))
                (p / 'payload_hashes.json').write_text('{}')
                env = dict(os.environ, GHA_ORCH_CPUS='1')
                r = subprocess.run([sys.executable, str(ROOT / 'examples/task_worker.py'), 'b0'],
                                   cwd=p, env=env, capture_output=True, text=True, timeout=15)
                self.assertEqual(r.returncode, expected, r.stderr)
                row = json.loads((p / 'out/rows.jsonl').read_text())
                self.assertEqual(row['timed_out'], expected == 1)
                hashes = json.loads((p / 'out/output_hashes.json').read_text())
                for name, digest in hashes.items():
                    self.assertEqual(hashlib.sha256((p / 'out' / name).read_bytes()).hexdigest(), digest)


if __name__ == '__main__':
    unittest.main()
