import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

# ensure src is importable
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.core import classify_queue, classify_batch, summarize

class TestCore(unittest.TestCase):
    def test_already_allocated(self):
        obs = {"allocated": True}
        res = classify_queue(obs)
        self.assertEqual(res["verdict"], "already_allocated")
        self.assertEqual(res["action"], "out_of_scope")

    def test_inconclusive_missing_expected(self):
        obs = {"allocated": False, "waited_minutes": 5}
        res = classify_queue(obs)
        self.assertEqual(res["verdict"], "inconclusive")
        self.assertEqual(res["action"], "probe")

    def test_incident_overrides_stalled(self):
        obs = {"allocated": False, "waited_minutes": 30, "expected_wait_minutes": 5,
               "position_delta": 0, "platform_status": "incident"}
        res = classify_queue(obs)
        self.assertEqual(res["verdict"], "platform_incident")
        self.assertEqual(res["action"], "wait_or_switch")

    def test_likely_stalled_requires_zero_delta(self):
        obs = {"allocated": False, "waited_minutes": 30, "expected_wait_minutes": 5,
               "position_delta": 0, "platform_status": "normal"}
        res = classify_queue(obs)
        self.assertEqual(res["verdict"], "likely_stalled")

    def test_moving_position_stays_normal(self):
        obs = {"allocated": False, "waited_minutes": 30, "expected_wait_minutes": 5,
               "position_delta": 2, "platform_status": "normal"}
        res = classify_queue(obs)
        self.assertEqual(res["verdict"], "normal_queue")

    def test_congestion_threshold(self):
        obs = {"allocated": False, "waited_minutes": 12, "expected_wait_minutes": 10,
               "platform_status": "congested"}
        res = classify_queue(obs, congestion_ratio=1.0)
        self.assertEqual(res["verdict"], "platform_congestion")

    def test_unknown_no_signal(self):
        obs = {"allocated": False, "waited_minutes": 20, "expected_wait_minutes": 9,
               "position": None, "position_delta": None}
        res = classify_queue(obs)
        self.assertEqual(res["verdict"], "unknown_no_signal")

    def test_normal_queue(self):
        obs = {"allocated": False, "waited_minutes": 2, "expected_wait_minutes": 10,
               "position_delta": 1, "platform_status": "normal"}
        res = classify_queue(obs)
        self.assertEqual(res["verdict"], "normal_queue")

    def test_wait_ratio_rounding(self):
        obs = {"allocated": False, "waited_minutes": 1, "expected_wait_minutes": 3}
        res = classify_queue(obs)
        self.assertEqual(res["wait_ratio"], round(1/3, 4))

    def test_wait_ratio_none(self):
        obs = {"allocated": False, "waited_minutes": 5, "expected_wait_minutes": 0}
        res = classify_queue(obs)
        self.assertIsNone(res["wait_ratio"])

    def test_batch_all_normal(self):
        obs = [
            {"allocated": False, "waited_minutes": 2, "expected_wait_minutes": 10},
            {"allocated": True}
        ]
        batch = classify_batch(obs)
        self.assertEqual(batch["verdict"], "all_normal")

    def test_batch_has_stalled(self):
        obs = [
            {"allocated": False, "waited_minutes": 30, "expected_wait_minutes": 5,
             "position_delta": 0},
            {"allocated": False, "waited_minutes": 2, "expected_wait_minutes": 10}
        ]
        batch = classify_batch(obs)
        self.assertEqual(batch["verdict"], "has_stalled")

    def test_batch_needs_attention(self):
        obs = [
            {"allocated": False, "waited_minutes": 12, "expected_wait_minutes": 10,
             "platform_status": "congested"},
            {"allocated": False, "waited_minutes": 2, "expected_wait_minutes": 10}
        ]
        batch = classify_batch(obs)
        self.assertEqual(batch["verdict"], "needs_attention")

    def test_batch_inconclusive_empty(self):
        batch = classify_batch([])
        self.assertEqual(batch["verdict"], "inconclusive")

    def test_summarize_single(self):
        res = {"verdict": "normal_queue", "action": "keep_waiting"}
        self.assertEqual(summarize(res), "verdict=normal_queue action=keep_waiting")

    def test_summarize_batch(self):
        batch = {"verdict": "all_normal", "total": 3}
        self.assertEqual(summarize(batch), "verdict=all_normal total=3")

class TestCLI(unittest.TestCase):
    def run_cli(self, data, args):
        with tempfile.NamedTemporaryFile("w+", delete=False) as tf:
            json.dump(data, tf)
            tf_path = tf.name
        cmd = [sys.executable, str(Path(__file__).parents[1] / "src" / "cli.py"),
               "--input", tf_path] + args
        proc = subprocess.run(cmd, capture_output=True, text=True)
        os.unlink(tf_path)
        return proc

    def test_cli_normal_exit(self):
        data = {"allocated": False, "waited_minutes": 1, "expected_wait_minutes": 10}
        proc = self.run_cli(data, [])
        self.assertEqual(proc.returncode, 0)
        self.assertIn("verdict=normal_queue", proc.stdout)

    def test_cli_stalled_exit(self):
        data = {"allocated": False, "waited_minutes": 30, "expected_wait_minutes": 5,
                "position_delta": 0}
        proc = self.run_cli(data, [])
        self.assertEqual(proc.returncode, 2)
        self.assertIn("verdict=likely_stalled", proc.stdout)

    def test_cli_batch_attention_exit(self):
        data = [
            {"allocated": False, "waited_minutes": 12, "expected_wait_minutes": 10,
             "platform_status": "congested"},
            {"allocated": False, "waited_minutes": 1, "expected_wait_minutes": 10}
        ]
        proc = self.run_cli(data, [])
        self.assertEqual(proc.returncode, 1)
        self.assertIn("verdict=needs_attention", proc.stdout)

if __name__ == "__main__":
    unittest.main()
