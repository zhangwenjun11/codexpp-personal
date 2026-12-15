import io
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import build_budget as budget


class BudgetTests(unittest.TestCase):
    def test_summary_includes_retries_and_handles_missing_measurements(self):
        def stage(value, status=0, target="shared"):
            return json.dumps(dict(target=target, deviceWriteBytes=value, exitCode=status,
                                   cacheBefore=15, cacheAfter=20, minFreeSampled=budget.MIN_FREE))

        rows = [stage(3 * budget.GB, 101), stage(3 * budget.GB)]
        with patch("sys.stderr", new_callable=io.StringIO) as stderr:
            result = budget.summarize(rows)
            self.assertIn("5 GB", stderr.getvalue())
        self.assertEqual(result["failedStages"], 1)
        self.assertEqual(result["deviceWriteBytes"], 6 * budget.GB)
        partial = budget.summarize([stage(25), stage(None)])
        self.assertIsNone(partial["deviceWriteBytes"])
        self.assertEqual(partial["measuredWriteBytes"], 25)
        for invalid in [[], [stage(0), stage(1, target="other")]]:
            with self.assertRaises(ValueError):
                budget.summarize(invalid)

    def test_one_physical_drive_only(self):
        def driver(key, disk, value):
            return {"IORegistryEntryID": key, "Statistics": {"Bytes (Write)": value},
                    "IORegistryEntryChildren": [{"Whole": True, "BSD Name": disk}]}

        rows = [driver(10, "disk3", 450), driver(11, "disk0", 400)]
        self.assertEqual(budget.write_counter(rows, "disk0"), (11, 400))
        self.assertIsNone(budget.write_counter(rows, "disk8"))
        for end in [None, (12, 600), (11, 20)]:
            self.assertIsNone(budget.delta((11, 400), end))

    @patch.object(budget, "counter", return_value=None)
    @patch.object(budget, "cache_bytes", return_value=0)
    @patch.object(budget.subprocess, "Popen")
    @patch.object(budget.shutil, "disk_usage")
    def test_pause_before_build(self, disk, popen, cache, counter):
        disk.return_value = SimpleNamespace(free=budget.MIN_FREE - 1)
        log = io.StringIO()
        self.assertEqual(budget.run(Path.cwd(), ["cargo", "test", "--release", "--locked"], log), 75)
        popen.assert_not_called()
        self.assertIsNone(json.loads(log.getvalue())["deviceWriteBytes"])

    @patch.object(budget, "counter", side_effect=[(42, 100), (42, 190)])
    @patch.object(budget, "cache_bytes", return_value=20)
    @patch.object(budget.subprocess, "Popen")
    @patch.object(budget.shutil, "disk_usage")
    def test_environment_and_failure(self, disk, popen, cache, counter):
        disk.return_value = SimpleNamespace(free=budget.MIN_FREE)
        popen.return_value.__enter__.return_value.wait.return_value = 101
        log = io.StringIO()
        for args in [[], ["--release", "--locked", "-j2"], ["--release", "--locked", "--target-dir=x"]]:
            with self.assertRaises(ValueError):
                budget.run(Path.cwd(), ["cargo", "test", *args], log)
        popen.assert_not_called()
        args = ["cargo", "test", "--release", "--locked", "--", "foo"]
        self.assertEqual(budget.run(Path.cwd(), args, log), 101)
        env = popen.call_args.kwargs["env"]
        self.assertEqual(env["CARGO_BUILD_JOBS"], "1")
        self.assertEqual(env["CARGO_TARGET_DIR"], str(Path.cwd()))
        self.assertEqual(env["CARGO_INCREMENTAL"], "0")
        self.assertEqual(env["CARGO_PROFILE_RELEASE_INCREMENTAL"], "false")
        self.assertEqual(json.loads(log.getvalue())["deviceWriteBytes"], 90)


if __name__ == "__main__":
    unittest.main()
