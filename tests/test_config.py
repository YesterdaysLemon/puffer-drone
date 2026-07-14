from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from puffer_drone.__main__ import main
from puffer_drone.config import ConfigValidationError, validate_config

VALID_CONFIG = """
[base]
env_name = drone

[vec]
total_agents = 4096
num_buffers = 2

[env]
num_drones = 64
hover_frac = 0.35
race_frac = 0.65
sphere_frac = 0
cube_frac = 0
flag_frac = 0

[train]
horizon = 64
minibatch_size = 32768
""".strip()


class ConfigValidationTests(unittest.TestCase):
    def write_config(self, directory: str, text: str = VALID_CONFIG) -> Path:
        path = Path(directory) / "drone.ini"
        path.write_text(text + "\n", encoding="utf-8")
        return path

    def test_valid_config_returns_normalized_layout(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_config(directory)
            result = validate_config(path)

        self.assertEqual(result["total_agents"], 4096)
        self.assertEqual(result["agents_per_buffer"], 2048)
        self.assertEqual(result["rollout_batch_size"], 262144)
        self.assertEqual(
            result["fractions"],
            {"hover": 0.35, "race": 0.65, "sphere": 0.0, "cube": 0.0, "flag": 0.0},
        )

    def test_validate_cli_succeeds(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_config(directory)
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = main(["validate", str(path)])

        self.assertEqual(code, 0)
        self.assertIn("valid:", stdout.getvalue())
        self.assertIn('"rollout_batch_size": 262144', stdout.getvalue())

    def test_rejects_negative_and_missing_task_fractions(self) -> None:
        invalid = VALID_CONFIG.replace("hover_frac = 0.35", "hover_frac = -0.1")
        invalid = invalid.replace("flag_frac = 0\n", "")
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_config(directory, invalid)
            with self.assertRaises(ConfigValidationError) as raised:
                validate_config(path)

        message = str(raised.exception)
        self.assertIn("hover_frac", message)
        self.assertIn("flag_frac", message)

    def test_accepts_pure_race_and_rejects_zero_total(self) -> None:
        pure_race = VALID_CONFIG.replace("hover_frac = 0.35", "hover_frac = 0")
        pure_race = pure_race.replace("race_frac = 0.65", "race_frac = 1")
        zero_total = pure_race.replace("race_frac = 1", "race_frac = 0")
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(
                validate_config(self.write_config(directory, pure_race))["fractions"]["race"],
                1.0,
            )
            with self.assertRaises(ConfigValidationError) as raised:
                validate_config(self.write_config(directory, zero_total))

        self.assertIn("positive total", str(raised.exception))

    def test_rejects_aliases_and_malformed_integer_underscores(self) -> None:
        invalid = VALID_CONFIG.replace("[vec]", "[vector]")
        invalid = invalid.replace("minibatch_size = 32768", "minibatch = 32768")
        invalid = invalid.replace("num_drones = 64", "num_drones = 6__4")
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_config(directory, invalid)
            with self.assertRaises(ConfigValidationError) as raised:
                validate_config(path)

        message = str(raised.exception)
        self.assertIn("[vec] total_agents", message)
        self.assertIn("[train] minibatch_size", message)
        self.assertIn("num_drones", message)

    def test_invalid_utf8_returns_domain_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "drone.ini"
            path.write_bytes(b"\xff\xfe")
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = main(["validate", str(path)])

        self.assertEqual(code, 2)
        self.assertIn("cannot read", stderr.getvalue())

    def test_rejects_bad_tiling_and_oversize_minibatch(self) -> None:
        invalid = VALID_CONFIG.replace("total_agents = 4096", "total_agents = 384")
        invalid = invalid.replace("num_buffers = 2", "num_buffers = 4")
        invalid = invalid.replace("minibatch_size = 32768", "minibatch_size = 50000")
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_config(directory, invalid)
            with self.assertRaises(ConfigValidationError) as raised:
                validate_config(path)

        message = str(raised.exception)
        self.assertIn("whole number of drone groups", message)
        self.assertIn("minibatch_size must be divisible", message)
        self.assertIn("cannot exceed total_agents * horizon", message)

    def test_rejects_total_agents_divisibility(self) -> None:
        invalid = VALID_CONFIG.replace("total_agents = 4096", "total_agents = 4101")
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_config(directory, invalid)
            with self.assertRaises(ConfigValidationError) as raised:
                validate_config(path)

        message = str(raised.exception)
        self.assertIn("divisible by [env] num_drones", message)
        self.assertIn("divisible by [vec] num_buffers", message)


if __name__ == "__main__":
    unittest.main()
