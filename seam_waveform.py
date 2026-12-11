"""Render loop seams on shared axes in a standalone SVG."""

from pathlib import Path


def write_waveform(path, samples, sample_rate, start, requested, proposed):
    """Show the samples on both sides of each actual preview wrap."""
    window_frames = min(
        max(1, sample_rate // 500),
        requested.end - start,
        proposed.end - start,
    )
    requested_window = _seam_samples(samples, start, requested.end, window_frames)
    proposed_window = _seam_samples(samples, start, proposed.end, window_frames)
    peak = max(abs(sample) for sample in requested_window + proposed_window)
    peak = max(1, peak)
    window_ms = 1000 * window_frames / sample_rate

    requested_panel = _panel(
        "Requested end", requested, requested_window, peak, window_ms, "#ad4529", 74
    )
    proposed_panel = _panel(
        "Proposed end", proposed, proposed_window, peak, window_ms, "#087d72", 294
    )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="768" height="512"
    viewBox="0 0 768 512" role="img" aria-labelledby="title description">
  <title id="title">Loop seam close-up</title>
  <desc id="description">
    The requested and proposed loop seams on identical time and PCM amplitude
    axes. The dashed line marks the wrap between the last and first samples.
  </desc>
  <style>
    text {{ fill: #202b3a; font: 13px system-ui, sans-serif; }}
    .heading {{ font-size: 24px; font-weight: bold; }}
    .label {{ font-size: 17px; font-weight: bold; }}
    .grid {{ stroke: #d8dee6; stroke-width: 1; }}
    .seam {{ stroke: #545e6b; stroke-dasharray: 4 4; }}
  </style>
  <rect width="768" height="512" fill="#fff"/>
  <text x="28" y="36" class="heading">Loop seam close-up</text>
  <text x="28" y="59">Time from wrap (ms) · Sample value (PCM counts)</text>
  {requested_panel}
  {proposed_panel}
</svg>
"""
    Path(path).write_text(svg, encoding="utf-8")


def _seam_samples(samples, start, end, window_frames):
    tail = tuple(samples[end - window_frames:end])
    head = tuple(samples[start:start + window_frames])
    return tail + head


def _panel(label, metrics, samples, peak, window_ms, color, top):
    left, right = 88, 738
    upper, middle, lower = 46, 104, 162
    seam_x = (left + right) / 2
    frame_width = (right - left) / len(samples)
    half_window = len(samples) // 2
    points = [
        (left + (index + 0.5) * frame_width, middle - (middle - upper) * sample / peak)
        for index, sample in enumerate(samples)
    ]
    trace = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
    seam_points = "".join(
        f'<circle cx="{x:.2f}" cy="{y:.2f}" r="3" fill="{color}"/>'
        for x, y in points[half_window - 1:half_window + 1]
    )
    grid = "\n    ".join(
        f'<path class="grid" d="M{left} {y}H{right}"/>'
        f'<text x="{left - 8}" y="{y}" text-anchor="end" dominant-baseline="middle">'
        f'{value}</text>'
        for y, value in [(upper, peak), (middle, 0), (lower, -peak)]
    )
    time_label = f"{window_ms:.4g}"

    return f"""<g transform="translate(0 {top})">
    <text x="28" y="20" class="label">{label}</text>
    <text x="{right}" y="20" text-anchor="end">
      End frame {metrics.end} · Jump {metrics.jump} · Slope mismatch {metrics.slope_mismatch}
    </text>
    {grid}
    <line x1="{seam_x}" x2="{seam_x}" y1="{upper}" y2="{lower}" class="seam"/>
    <polyline fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round"
      points="{trace}"/>
    {seam_points}
    <text x="{left}" y="184" text-anchor="middle">−{time_label}</text>
    <text x="{seam_x}" y="184" text-anchor="middle">0</text>
    <text x="{right}" y="184" text-anchor="middle">+{time_label}</text>
  </g>"""
