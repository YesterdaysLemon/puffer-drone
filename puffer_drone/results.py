"""Dependency-free reports for PufferLib 4.0 JSON training logs."""

from __future__ import annotations

import html
import json
import math
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any


class ReportError(ValueError):
    """Raised when a PufferLib log cannot be converted into a report."""


def _finite_number(value: object) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def last_finite(values: Iterable[object]) -> float | None:
    """Return the last finite numeric item, ignoring null/NaN/infinity tails."""

    sequence = list(values)
    for value in reversed(sequence):
        number = _finite_number(value)
        if number is not None:
            return number
    return None


def load_log(path: str | Path) -> dict[str, Any]:
    """Load and structurally validate a PufferLib 4.0 metrics JSON log."""

    log_path = Path(path)
    try:
        with log_path.open("r", encoding="utf-8") as log_file:
            payload = json.load(log_file)
    except (OSError, UnicodeError) as exc:
        raise ReportError(f"cannot read {log_path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ReportError(f"invalid JSON in {log_path}: {exc}") from exc

    if not isinstance(payload, dict):
        raise ReportError("PufferLib log root must be a JSON object")
    metrics = payload.get("metrics")
    if not isinstance(metrics, dict) or not metrics:
        raise ReportError("PufferLib 4.0 log must contain a non-empty metrics object")
    for name, values in metrics.items():
        if not isinstance(name, str):
            raise ReportError("metric names must be strings")
        if not isinstance(values, list):
            raise ReportError(f"metric {name!r} must be an array")
    return payload


def _find_metric(
    metrics: Mapping[str, Sequence[object]],
    preferences: Sequence[str],
) -> str | None:
    names = list(metrics)
    for preference in preferences:
        folded = preference.casefold()
        for name in names:
            name_folded = name.casefold()
            if (name_folded == folded or name_folded.endswith("/" + folded)) and last_finite(
                metrics[name]
            ) is not None:
                return name
    return None


def _primary_metric(
    metrics: Mapping[str, Sequence[object]],
    x_metric: str | None,
    configured_metric: object = None,
) -> str | None:
    preferences: list[str] = []
    if isinstance(configured_metric, str) and configured_metric:
        preferences.extend((f"env/{configured_metric}", configured_metric))
    preferences.extend(
        ("env/perf", "perf", "env/score", "score", "env/episode_return", "episode_return")
    )
    preferred = _find_metric(
        metrics,
        preferences,
    )
    if preferred is not None and preferred != x_metric:
        return preferred

    keywords = ("score", "return", "success", "reward", "progress")
    for keyword in keywords:
        for name, values in metrics.items():
            if name != x_metric and keyword in name.casefold() and last_finite(values) is not None:
                return name
    for name, values in metrics.items():
        if name != x_metric and last_finite(values) is not None:
            return name
    return None


def _curve_metric_names(
    metrics: Mapping[str, Sequence[object]],
    primary: str | None,
) -> list[str]:
    # Keep the canonical drone chart on a comparable 0..1 scale. Raw score,
    # distance, and episode-return series otherwise flatten the success curves.
    normalized_preferences = (
        "env/perf",
        "env/hover/perf",
        "env/race/perf",
        "env/race/completed",
        "env/hover/oob",
        "env/race/oob",
    )
    names: list[str] = []
    for preferred in normalized_preferences:
        if preferred in metrics and last_finite(metrics[preferred]) is not None:
            names.append(preferred)

    if names:
        return names

    if primary is not None and last_finite(metrics[primary]) is not None:
        names.append(primary)
    for name, values in metrics.items():
        folded = name.casefold()
        if (
            ("hover" in folded or "race" in folded)
            and last_finite(values) is not None
            and name not in names
        ):
            names.append(name)
    return names[:7]


def _series_points(
    values: Sequence[object],
    x_values: Sequence[object] | None,
) -> list[tuple[float, float]]:
    points: list[tuple[float, float]] = []
    for index, value in enumerate(values):
        y_value = _finite_number(value)
        if y_value is None:
            continue
        if x_values is None:
            x_value = float(index)
        elif index < len(x_values):
            candidate = _finite_number(x_values[index])
            if candidate is None:
                continue
            x_value = candidate
        else:
            continue
        points.append((x_value, y_value))
    return points


def _format_number(value: float | int) -> str:
    number = float(value)
    magnitude = abs(number)
    if number == 0:
        return "0"
    if magnitude >= 1_000_000 or magnitude < 0.001:
        return f"{number:.4g}"
    return f"{number:.6g}"


def _svg_document(
    series: Sequence[tuple[str, Sequence[tuple[float, float]]]],
    x_label: str,
) -> str:
    width, height = 960, 540
    left, right, top, bottom = 86, 30, 66, 72
    plot_width = width - left - right
    plot_height = height - top - bottom
    colors = ("#42d392", "#6ea8fe", "#ffb454", "#e879f9", "#f87171", "#22d3ee", "#a3e635")

    all_points = [point for _name, points in series for point in points]
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">'
        ),
        '<title id="title">Puffer drone learning curve</title>',
        '<desc id="desc">Finite training metrics plotted from a PufferLib 4.0 JSON log.</desc>',
        '<rect width="100%" height="100%" fill="#0b1020"/>',
        (
            '<text x="48" y="36" fill="#f8fafc" font-family="system-ui,sans-serif" '
            'font-size="24" font-weight="700">Puffer Drone Learning Curve</text>'
        ),
    ]

    if not all_points:
        lines.extend(
            [
                (
                    '<rect x="86" y="66" width="844" height="402" rx="8" '
                    'fill="#11182b" stroke="#334155"/>'
                ),
                (
                    '<text x="480" y="270" fill="#94a3b8" text-anchor="middle" '
                    'font-family="system-ui,sans-serif" font-size="18">'
                    "No finite learning metrics found</text>"
                ),
                "</svg>",
            ]
        )
        return "\n".join(lines) + "\n"

    min_x = min(point[0] for point in all_points)
    max_x = max(point[0] for point in all_points)
    min_y = min(point[1] for point in all_points)
    max_y = max(point[1] for point in all_points)
    if min_x == max_x:
        min_x -= 0.5
        max_x += 0.5
    if min_y == max_y:
        padding = max(0.5, abs(min_y) * 0.05)
        min_y -= padding
        max_y += padding
    elif min_y >= 0.0 and max_y <= 1.0:
        min_y, max_y = 0.0, 1.0

    def x_scale(value: float) -> float:
        return left + (value - min_x) * plot_width / (max_x - min_x)

    def y_scale(value: float) -> float:
        return top + (max_y - value) * plot_height / (max_y - min_y)

    lines.append(
        f'<rect x="{left}" y="{top}" width="{plot_width}" height="{plot_height}" '
        'rx="8" fill="#11182b" stroke="#334155"/>'
    )
    for tick in range(6):
        fraction = tick / 5
        x = left + fraction * plot_width
        y = top + fraction * plot_height
        x_value = min_x + fraction * (max_x - min_x)
        y_value = max_y - fraction * (max_y - min_y)
        lines.append(
            f'<line x1="{x:.2f}" y1="{top}" x2="{x:.2f}" '
            f'y2="{top + plot_height}" stroke="#253047" stroke-width="1"/>'
        )
        lines.append(
            f'<line x1="{left}" y1="{y:.2f}" x2="{left + plot_width}" '
            f'y2="{y:.2f}" stroke="#253047" stroke-width="1"/>'
        )
        lines.append(
            f'<text x="{x:.2f}" y="{top + plot_height + 24}" fill="#94a3b8" '
            'text-anchor="middle" font-family="ui-monospace,monospace" font-size="12">'
            f"{html.escape(_format_number(x_value))}</text>"
        )
        lines.append(
            f'<text x="{left - 12}" y="{y + 4:.2f}" fill="#94a3b8" '
            'text-anchor="end" font-family="ui-monospace,monospace" font-size="12">'
            f"{html.escape(_format_number(y_value))}</text>"
        )

    lines.append(
        f'<text x="{left + plot_width / 2:.2f}" y="{height - 18}" fill="#cbd5e1" '
        'text-anchor="middle" font-family="system-ui,sans-serif" font-size="14">'
        f"{html.escape(x_label)}</text>"
    )
    vertical_center = top + plot_height / 2
    lines.append(
        f'<text x="20" y="{vertical_center:.2f}" fill="#cbd5e1" text-anchor="middle" '
        'font-family="system-ui,sans-serif" font-size="14" '
        f'transform="rotate(-90 20 {vertical_center:.2f})">metric value</text>'
    )

    for index, (name, points) in enumerate(series):
        color = colors[index % len(colors)]
        escaped_name = html.escape(name)
        coordinates = " ".join(f"{x_scale(x):.2f},{y_scale(y):.2f}" for x, y in points)
        if len(points) >= 2:
            lines.append(
                f'<polyline points="{coordinates}" fill="none" stroke="{color}" '
                'stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">'
                f"<title>{escaped_name}</title></polyline>"
            )
        elif points:
            x, y = points[0]
            lines.append(
                f'<circle cx="{x_scale(x):.2f}" cy="{y_scale(y):.2f}" r="4" '
                f'fill="{color}"><title>{escaped_name}</title></circle>'
            )
        legend_x = left + 16 + (index % 3) * 270
        legend_y = top + 24 + (index // 3) * 22
        lines.append(
            f'<line x1="{legend_x}" y1="{legend_y - 4}" x2="{legend_x + 20}" '
            f'y2="{legend_y - 4}" stroke="{color}" stroke-width="3"/>'
        )
        lines.append(
            f'<text x="{legend_x + 27}" y="{legend_y}" fill="#e2e8f0" '
            'font-family="system-ui,sans-serif" font-size="12">'
            f"{escaped_name}</text>"
        )

    lines.append("</svg>")
    return "\n".join(lines) + "\n"


def _markdown_table(metrics: Mapping[str, float]) -> str:
    if not metrics:
        return "_No finite metrics were present._"
    lines = ["| Metric | Last finite value |", "| --- | ---: |"]
    for name, value in metrics.items():
        safe_name = name.replace("\\", "\\\\").replace("|", "\\|")
        lines.append(f"| `{safe_name}` | {_format_number(value)} |")
    return "\n".join(lines)


def build_summary(payload: Mapping[str, Any], source: str | Path) -> dict[str, Any]:
    """Build the JSON-serializable summary without writing any artifacts."""

    metrics: Mapping[str, Sequence[object]] = payload["metrics"]
    final_metrics = {
        name: final
        for name, values in metrics.items()
        if (final := last_finite(values)) is not None
    }
    hover_metrics = {
        name: value for name, value in final_metrics.items() if "hover" in name.casefold()
    }
    race_metrics = {
        name: value for name, value in final_metrics.items() if "race" in name.casefold()
    }
    x_metric = _find_metric(metrics, ("agent_steps", "global_step", "steps", "epoch", "uptime"))
    sweep = payload.get("sweep")
    configured_metric = sweep.get("metric") if isinstance(sweep, Mapping) else None
    primary = _primary_metric(metrics, x_metric, configured_metric)
    curve_names = _curve_metric_names(metrics, primary)
    x_values = metrics[x_metric] if x_metric is not None else None
    curve_points = {name: len(_series_points(metrics[name], x_values)) for name in curve_names}
    sample_count = max((len(values) for values in metrics.values()), default=0)
    parameters = {key: value for key, value in payload.items() if key != "metrics"}

    return {
        "format": "pufferlib-4.0",
        "source": Path(source).name,
        "sample_count": sample_count,
        "metric_count": len(metrics),
        "primary_metric": primary,
        "final_metrics": final_metrics,
        "hover_metrics": hover_metrics,
        "race_metrics": race_metrics,
        "curve": {
            "x_metric": x_metric or "sample_index",
            "series": curve_points,
        },
        "parameters": parameters,
    }


def _report_markdown(summary: Mapping[str, Any]) -> str:
    primary = summary["primary_metric"]
    final_metrics: Mapping[str, float] = summary["final_metrics"]
    primary_text = (
        _format_number(final_metrics[primary])
        if primary is not None and primary in final_metrics
        else "n/a"
    )
    return "\n".join(
        [
            "# Puffer Drone Training Report",
            "",
            f"- Source: `{Path(summary['source']).name}`",
            f"- Samples: {summary['sample_count']}",
            f"- Metrics: {summary['metric_count']}",
            f"- Primary metric: `{primary or 'n/a'}` ({primary_text})",
            "- Effective configuration: `effective-config.json`",
            "",
            "## Learning Curve",
            "",
            "![Learning curve](learning_curve.svg)",
            "",
            "The curve omits null, non-numeric, NaN, and infinite samples.",
            "",
            "## Hover Metrics",
            "",
            _markdown_table(summary["hover_metrics"]),
            "",
            "## Race Metrics",
            "",
            _markdown_table(summary["race_metrics"]),
            "",
            "## All Final Metrics",
            "",
            _markdown_table(final_metrics),
            "",
        ]
    )


def generate_report(log_path: str | Path, output_dir: str | Path) -> dict[str, Path]:
    """Generate summary, effective config, Markdown, and SVG artifacts."""

    source = Path(log_path)
    output = Path(output_dir)
    payload = load_log(source)
    summary = build_summary(payload, source)
    metrics: Mapping[str, Sequence[object]] = payload["metrics"]
    x_metric: str | None = None
    if summary["curve"]["x_metric"] != "sample_index":
        x_metric = summary["curve"]["x_metric"]
    x_values = metrics[x_metric] if x_metric is not None else None
    curve_series = [
        (name, _series_points(metrics[name], x_values)) for name in summary["curve"]["series"]
    ]

    try:
        output.mkdir(parents=True, exist_ok=True)
        summary_path = output / "summary.json"
        effective_config_path = output / "effective-config.json"
        markdown_path = output / "report.md"
        svg_path = output / "learning_curve.svg"
        source_path = source.resolve()
        collisions = [
            path.name
            for path in (summary_path, effective_config_path, markdown_path, svg_path)
            if path.resolve() == source_path
        ]
        if collisions:
            raise ReportError(
                "report output would overwrite its input log: " + ", ".join(collisions)
            )
        summary_path.write_text(
            json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        effective_config_path.write_text(
            json.dumps(summary["parameters"], indent=2, sort_keys=True, allow_nan=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        markdown_path.write_text(_report_markdown(summary), encoding="utf-8", newline="\n")
        svg_path.write_text(
            _svg_document(curve_series, summary["curve"]["x_metric"]),
            encoding="utf-8",
            newline="\n",
        )
    except ReportError:
        raise
    except (OSError, TypeError, ValueError) as exc:
        raise ReportError(f"cannot write report to {output}: {exc}") from exc

    return {
        "summary": summary_path,
        "effective_config": effective_config_path,
        "markdown": markdown_path,
        "curve": svg_path,
    }
