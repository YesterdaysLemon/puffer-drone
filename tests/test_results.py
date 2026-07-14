from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from puffer_drone.__main__ import main
from puffer_drone.results import ReportError, generate_report, last_finite


class ResultReportTests(unittest.TestCase):
    def sample_log(self) -> dict[str, object]:
        return {
            "env_name": "drone",
            "seed": 7,
            "metrics": {
                "agent_steps": [0, 1000, 2000, 3000, 4000],
                "env/score": [0.1, 0.4, 0.9, None, float("nan")],
                "env/hover_success": [0.05, 0.25, float("inf"), 0.8, float("nan")],
                "env/race_progress": [0.1, 0.3, 0.55, float("-inf"), None],
                "loss/policy": [1.4, 1.0, 0.8, 0.6, None],
            },
        }

    def write_log(self, directory: str, payload: object | None = None) -> Path:
        path = Path(directory) / "run.json"
        path.write_text(
            json.dumps(self.sample_log() if payload is None else payload),
            encoding="utf-8",
        )
        return path

    def test_last_finite_skips_invalid_tail(self) -> None:
        self.assertEqual(last_finite([1, "2.5", None, float("inf"), float("nan")]), 2.5)
        self.assertIsNone(last_finite([None, "not-a-number", float("nan")]))

    def test_generate_report_writes_all_artifacts_and_surfaces_tasks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            log_path = self.write_log(directory)
            output = Path(directory) / "artifacts"
            artifacts = generate_report(log_path, output)

            self.assertEqual(
                set(artifacts),
                {"summary", "effective_config", "markdown", "curve"},
            )
            self.assertTrue(all(path.is_file() for path in artifacts.values()))

            summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
            effective_config = json.loads(
                (output / "effective-config.json").read_text(encoding="utf-8")
            )
            markdown = (output / "report.md").read_text(encoding="utf-8")
            svg = (output / "learning_curve.svg").read_text(encoding="utf-8")

        self.assertEqual(summary["format"], "pufferlib-4.0")
        self.assertEqual(effective_config, {"env_name": "drone", "seed": 7})
        self.assertEqual(summary["final_metrics"]["env/score"], 0.9)
        self.assertEqual(summary["hover_metrics"]["env/hover_success"], 0.8)
        self.assertEqual(summary["race_metrics"]["env/race_progress"], 0.55)
        self.assertEqual(summary["curve"]["x_metric"], "agent_steps")
        self.assertIn("## Hover Metrics", markdown)
        self.assertIn("## Race Metrics", markdown)
        self.assertIn("learning_curve.svg", markdown)
        self.assertIn("effective-config.json", markdown)
        self.assertIn("<svg", svg)
        self.assertIn("env/hover_success", svg)
        self.assertIn("env/race_progress", svg)

    def test_report_cli_succeeds(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            log_path = self.write_log(directory)
            output = Path(directory) / "cli-report"
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = main(["report", str(log_path), "--output-dir", str(output)])
            exists = (output / "summary.json").is_file()

        self.assertEqual(code, 0)
        self.assertTrue(exists)
        self.assertIn("report written", stdout.getvalue())

    def test_canonical_drone_curve_prefers_comparable_normalized_metrics(self) -> None:
        payload = {
            "sweep": {"metric": "perf"},
            "metrics": {
                "agent_steps": [0, 1],
                "env/score": [1, 500],
                "env/perf": [0.1, 0.8],
                "env/hover/perf": [0.1, 0.7],
                "env/race/perf": [0.0, 0.9],
                "env/race/completed": [0.0, 0.4],
                "env/hover/oob": [1.0, 0.0],
                "env/race/oob": [1.0, 0.1],
            }
        }
        with tempfile.TemporaryDirectory() as directory:
            log_path = self.write_log(directory, payload)
            output = Path(directory) / "report"
            generate_report(log_path, output)
            summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
            svg = (output / "learning_curve.svg").read_text(encoding="utf-8")

        self.assertNotIn("env/score", summary["curve"]["series"])
        self.assertEqual(summary["primary_metric"], "env/perf")
        self.assertIn("env/hover/perf", summary["curve"]["series"])
        self.assertIn("env/race/perf", summary["curve"]["series"])
        self.assertIn("env/race/completed", svg)

    def test_rejects_non_array_metric(self) -> None:
        payload = {"metrics": {"env/score": 1.0}}
        with tempfile.TemporaryDirectory() as directory:
            log_path = self.write_log(directory, payload)
            with self.assertRaises(ReportError) as raised:
                generate_report(log_path, Path(directory) / "out")

        self.assertIn("must be an array", str(raised.exception))

    def test_report_refuses_to_overwrite_its_input(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "summary.json"
            source.write_text(json.dumps(self.sample_log()), encoding="utf-8")
            before = source.read_bytes()
            with self.assertRaises(ReportError) as raised:
                generate_report(source, directory)
            after = source.read_bytes()

        self.assertEqual(before, after)
        self.assertIn("overwrite its input", str(raised.exception))

    def test_invalid_utf8_returns_domain_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "run.json"
            source.write_bytes(b"\xff\xfe")
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = main(["report", str(source), "--output-dir", directory])

        self.assertEqual(code, 2)
        self.assertIn("cannot read", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
