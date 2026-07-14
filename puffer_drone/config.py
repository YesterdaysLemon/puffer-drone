"""Validation for the PufferLib drone INI configuration.

PufferLib intentionally keeps configuration in plain INI files.  This module
checks the relationships which are easy to mistype but which the vectorizer
and trainer rely on for exact buffer and minibatch tiling.
"""

from __future__ import annotations

import configparser
import math
from collections.abc import Mapping
from pathlib import Path


class ConfigValidationError(ValueError):
    """Raised when a drone INI file is missing or internally inconsistent."""

    def __init__(self, errors: list[str] | tuple[str, ...] | str) -> None:
        if isinstance(errors, str):
            errors = [errors]
        self.errors = tuple(errors)
        detail = "\n".join(f"- {error}" for error in self.errors)
        super().__init__(f"Configuration validation failed:\n{detail}")


_INTEGER_FIELDS: Mapping[str, tuple[str, str]] = {
    "total_agents": ("vec", "total_agents"),
    "num_buffers": ("vec", "num_buffers"),
    "num_drones": ("env", "num_drones"),
    # This deliberately does not match env.hover_horizon/race_horizon.  The
    # trainer rollout horizon is a separate PufferLib setting.
    "horizon": ("train", "horizon"),
    "minibatch_size": ("train", "minibatch_size"),
}

_FRACTION_FIELDS: Mapping[str, str] = {
    "hover": "hover_frac",
    "race": "race_frac",
    "sphere": "sphere_frac",
    "cube": "cube_frac",
    "flag": "flag_frac",
}


def _read_ini(path: Path) -> configparser.ConfigParser:
    parser = configparser.ConfigParser(
        interpolation=None,
        inline_comment_prefixes=("#", ";"),
    )
    try:
        with path.open("r", encoding="utf-8") as config_file:
            parser.read_file(config_file)
    except (OSError, UnicodeError) as exc:
        raise ConfigValidationError(f"cannot read {path}: {exc}") from exc
    except configparser.Error as exc:
        raise ConfigValidationError(f"invalid INI syntax in {path}: {exc}") from exc
    return parser


def _required_integer(
    parser: configparser.ConfigParser,
    field: str,
    errors: list[str],
) -> int | None:
    section, option = _INTEGER_FIELDS[field]
    label = f"[{section}] {option}"
    if not parser.has_option(section, option):
        errors.append(f"missing required setting {label}")
        return None
    raw_value = parser.get(section, option)
    try:
        value = int(raw_value.strip(), 10)
    except ValueError:
        errors.append(f"{label} must be an integer, got {raw_value!r}")
        return None
    if value <= 0:
        errors.append(f"{label} must be positive, got {value}")
    return value


def _task_fractions(
    parser: configparser.ConfigParser,
    errors: list[str],
) -> dict[str, float]:
    fractions: dict[str, float] = {}
    for task, option in _FRACTION_FIELDS.items():
        label = f"[env] {option}"
        if not parser.has_option("env", option):
            errors.append(f"missing required task weight {label}")
            continue
        raw_value = parser.get("env", option)
        try:
            value = float(raw_value)
        except ValueError:
            errors.append(f"{label} must be a number, got {raw_value!r}")
            continue
        if not math.isfinite(value) or value < 0:
            errors.append(f"{label} must be finite and nonnegative, got {raw_value!r}")
        fractions[task] = value
    if fractions and sum(fractions.values()) <= 0:
        errors.append("[env] task weights must have a positive total")
    return fractions


def validate_parser(parser: configparser.ConfigParser) -> dict[str, object]:
    """Validate an already-loaded config and return its normalized key values."""

    errors: list[str] = []
    env_name = parser.get("base", "env_name", fallback=None)
    if env_name != "drone":
        errors.append(f"[base] env_name must be 'drone', got {env_name!r}")
    integers = {field: _required_integer(parser, field, errors) for field in _INTEGER_FIELDS}
    fractions = _task_fractions(parser, errors)

    total_agents = integers["total_agents"]
    num_buffers = integers["num_buffers"]
    num_drones = integers["num_drones"]
    horizon = integers["horizon"]
    minibatch_size = integers["minibatch_size"]

    if total_agents and num_drones and total_agents % num_drones:
        errors.append(
            "[vec] total_agents must be divisible by [env] num_drones "
            f"({total_agents} % {num_drones} != 0)"
        )
    if total_agents and num_buffers and total_agents % num_buffers:
        errors.append(
            "[vec] total_agents must be divisible by [vec] num_buffers "
            f"({total_agents} % {num_buffers} != 0)"
        )
    if total_agents and num_buffers and num_drones and total_agents % num_buffers == 0:
        agents_per_buffer = total_agents // num_buffers
        if agents_per_buffer % num_drones:
            errors.append(
                "agents per buffer must contain a whole number of drone groups "
                f"({agents_per_buffer} % {num_drones} != 0)"
            )
    if minibatch_size and horizon and minibatch_size % horizon:
        errors.append(
            "[train] minibatch_size must be divisible by [train] horizon "
            f"({minibatch_size} % {horizon} != 0)"
        )
    if total_agents and horizon and minibatch_size:
        rollout_batch_size = total_agents * horizon
        if minibatch_size > rollout_batch_size:
            errors.append(
                "[train] minibatch_size cannot exceed total_agents * horizon "
                f"({minibatch_size} > {rollout_batch_size})"
            )

    if errors:
        raise ConfigValidationError(errors)

    # The None values are impossible after the error check, but keeping the
    # normalization in one place makes the returned contract explicit.
    normalized: dict[str, object] = {
        field: value for field, value in integers.items() if value is not None
    }
    normalized["rollout_batch_size"] = int(total_agents) * int(horizon)
    normalized["agents_per_buffer"] = int(total_agents) // int(num_buffers)
    normalized["fractions"] = fractions
    return normalized


def validate_config(path: str | Path) -> dict[str, object]:
    """Validate *path* and return normalized values used by the checks."""

    config_path = Path(path)
    return validate_parser(_read_ini(config_path))
