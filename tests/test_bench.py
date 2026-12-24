"""Contract tests. All standard-library code, no simulator required."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from bench import HOLDOUT, PUBLIC, RTL, TASK
from bench.demo import ORACLE, STARTER, evaluate, sha, variant
from probe import read_cases, score


class Fixtures(unittest.TestCase):
    def test_source_is_pinned(self):
        self.assertEqual(sha(RTL), '3e0b48b771055ea50356cdff418decae16e7d9586a7f953e6799112b238bb63c')

    def test_splits(self):
        public, heldout = read_cases(PUBLIC), read_cases(HOLDOUT)
        self.assertEqual((len(public), len(heldout)), (12, 72))
        keys = {json.dumps(c["inputs"][:32]) for c in public + heldout}
        self.assertEqual(len(keys), 84)
        for c in public + heldout:
            self.assertEqual(c["inputs"][0][0], 1)
            for pins, out in zip(c["inputs"], c["outputs"]):
                self.assertFalse(pins[2] and out[1] == 3 and not pins[0])
                self.assertIn(out[1], (0, 1, 3))

    def test_starter_fails(self):
        self.assertEqual(evaluate(STARTER, HOLDOUT)["exact_traces"], 0)

    def test_oracle_matches_rtl(self):
        for data in [PUBLIC, HOLDOUT]:
            with self.subTest(data=data):
                self.assertEqual(evaluate(ORACLE, data)["reward"], 1)

    def test_proxy_blind_spot(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "partial.py"
            path.write_text(variant(["bypass", "pop"]))
            s = evaluate(path, HOLDOUT)
        self.assertEqual((s["count_matched_traces"], s["exact_traces"]), (72, 41))
        self.assertEqual(s["errors"]["plus2"], 99)
        self.assertEqual(s["reward"], 0)


class Verifier(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = read_cases(PUBLIC)[:1]

    def test_rejects_bad_shape(self):
        for bad in [[], None, [[]], [[[]] * 32], [[[-1, 0, 0, 0, 0, 0]] * 32],
                    [[[0.0] * 6] * 32], [[[False] * 6] * 32], [[[0, 0, 2, 1, 0, 0]] * 32]]:
            with self.assertRaises(ValueError):
                score(self.cases, bad)

    def test_each_pin_matters(self):
        for i in range(6):
            rows = [list(row) for row in self.cases[0]["outputs"]]
            rows[2][i] ^= 1
            s = score(self.cases, [rows], details=True)
            self.assertEqual(s["correct_cycles"], 31)
            self.assertEqual(s["first_mismatch"]["cycle"], 2)
            self.assertEqual(s["reward"], 0)

    def test_missing_file(self):
        self.assertEqual(evaluate(PUBLIC.parent / "absent.py", PUBLIC)["reward"], 0)

    def test_invalid_candidates_fail_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "broken.py"
            for source in ["raise RuntimeError()", "while True: pass", "x" * 65537,
                           "class Model:\n def step(self,*a): return [True]*6"]:
                path.write_text(source)
                s = evaluate(path, PUBLIC, timeout=0.3)
                self.assertEqual(s["reward"], 0)
                self.assertIn("invalid", s)

    def test_no_heldout_or_solution_in_image(self):
        files = {p.name for p in (TASK / "environment").rglob("*")}
        self.assertFalse(files & {"heldout.jsonl", "solve.sh", "test.sh"})
        self.assertNotEqual(sha(ORACLE), sha(STARTER))

    @unittest.skipUnless(os.name == "posix", "requires a POSIX shell")
    def test_harbor_scripts_in_temporary_directories(self):
        # Test file handoff and reward format independently of Docker.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            app = shutil.copytree(TASK / "environment", root / "app")
            tests = shutil.copytree(TASK / "tests", root / "tests")
            logs = root / "logs"
            env = dict(os.environ, APP_DIR=str(app), VERIFIER_LOGS=str(logs))

            def run(script):
                subprocess.run(["sh", str(script)], env=env, check=True,
                               capture_output=True, text=True, timeout=20)

            run(tests / "test.sh")
            self.assertEqual((logs / "reward.txt").read_text(), "0\n")
            run(TASK / "solution" / "solve.sh")
            run(tests / "test.sh")
            self.assertEqual((logs / "reward.txt").read_text(), "1\n")
            (app / "model.py").write_text("raise RuntimeError()")
            run(tests / "test.sh")
            self.assertEqual((logs / "reward.txt").read_text(), "0\n")


if __name__ == "__main__":
    unittest.main()
