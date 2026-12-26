"""Chart PNG rendering, CSV export, and Markdown report generation."""

from __future__ import annotations

import csv
import io
import math
from typing import Any

CSV_COLUMNS = (
    "epoch",
    "train_loss",
    "val_loss",
    "precision",
    "recall",
    "f1",
    "map50",
    "map5095",
    "lr0",
)


def _finite_float(val: Any) -> float | None:
    if isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val):
        return float(val)
    return None


def _fmt_float(val: Any, digits: int = 6) -> str:
    num = _finite_float(val)
    return f"{num:.{digits}f}" if num is not None else ""


def _fmt_cell(val: Any, digits: int = 4, fallback: str = "-") -> str:
    num = _finite_float(val)
    return f"{num:.{digits}f}" if num is not None else fallback


def _md_text(val: Any, fallback: str = "-") -> str:
    if val is None or val == "":
        return fallback
    text = str(val).replace("\r", " ").replace("\n", " ").replace("|", "/")
    text = text.replace("\u2014", "-").replace("\u2013", "-")
    return text.strip() or fallback


def render_chart_png(epochs: list[dict[str, Any]], title: str) -> bytes:
    """Render a 2-panel PNG (loss, mAP/F1). Raises RuntimeError if Pillow is missing."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError as exc:
        raise RuntimeError("Pillow is not installed. Install with: pip install -e .[charts]") from exc

    def font(size: int) -> Any:
        for name in ("DejaVuSans.ttf", "arial.ttf", "Arial.ttf", "Helvetica.ttc", "segoeui.ttf"):
            try:
                return ImageFont.truetype(name, size)
            except OSError:
                continue
        return ImageFont.load_default()

    def loss_of(row: dict[str, Any], prefix: str) -> float | None:
        total = _finite_float(row.get(f"{prefix}_loss"))
        if total is not None:
            return total
        parts = [_finite_float(row.get(f"{prefix}_{k}")) for k in ("box", "obj", "cls", "dfl")]
        found = [p for p in parts if p is not None]
        return sum(found) if found else None

    width, height = 1600, 720
    img = Image.new("RGB", (width, height), "#FFFFFF")
    draw = ImageDraw.Draw(img)
    f_title, f_axis, f_small = font(24), font(16), font(13)
    draw.text((40, 20), f"{title} (epoch {len(epochs)})", font=f_title, fill="#0F172A")

    panels = [
        (
            40, 80, 780, 680, "Loss",
            [("Train", "#1D4ED8", lambda r: loss_of(r, "train")), ("Val", "#B45309", lambda r: loss_of(r, "val"))],
            False,
        ),
        (
            820, 80, 1560, 680, "mAP / F1",
            [
                ("mAP@0.5", "#15803D", lambda r: _finite_float(r.get("map50"))),
                ("mAP@0.5:0.95", "#1D4ED8", lambda r: _finite_float(r.get("map5095"))),
                ("F1", "#7E22CE", lambda r: _finite_float(r.get("f1"))),
            ],
            True,
        ),
    ]
    for x0, y0, x1, y1, label, series, unit in panels:
        draw.rounded_rectangle((x0, y0, x1, y1), radius=8, outline="#CBD5E1", width=2)
        draw.text((x0 + 18, y0 + 12), label, font=f_axis, fill="#0F172A")
        lx = x1 - 20
        for name, color, _ in reversed(series):
            tw = int(draw.textlength(name, font=f_small))
            lx -= tw
            draw.text((lx, y0 + 14), name, font=f_small, fill="#1E293B")
            draw.rectangle((lx - 20, y0 + 16, lx - 8, y0 + 28), fill=color)
            lx -= 36
        px0, py0, px1, py1 = x0 + 60, y0 + 56, x1 - 24, y1 - 40
        draw.line([(px0, py1), (px1, py1)], fill="#475569", width=2)
        draw.line([(px0, py0), (px0, py1)], fill="#475569", width=2)
        data = [[(row.get("epoch", i), fn(row)) for i, row in enumerate(epochs)] for _, _, fn in series]
        values = [v for line in data for _, v in line if v is not None]
        if not values:
            draw.text((px0 + 20, py0 + 20), "Waiting for data", font=f_axis, fill="#475569")
            continue
        vmax = 1.0 if unit else max(values) * 1.05 or 1.0
        vmin = 0.0
        xs = [e for line in data for e, _ in line]
        xmin, xmax = min(xs), max(max(xs), min(xs) + 1)
        for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
            gy = py1 - frac * (py1 - py0)
            draw.line([(px0, gy), (px1, gy)], fill="#E2E8F0", width=1)
            tick = vmin + frac * (vmax - vmin)
            draw.text((x0 + 8, gy - 8), f"{tick:.2f}", font=f_small, fill="#475569")
        draw.text((px0, py1 + 10), f"epoch {xmin}", font=f_small, fill="#475569")
        draw.text((px1 - 70, py1 + 10), f"epoch {xmax}", font=f_small, fill="#475569")
        for (_, color, _), line in zip(series, data):
            pts = [
                (px0 + (e - xmin) / (xmax - xmin) * (px1 - px0), py1 - (v - vmin) / (vmax - vmin) * (py1 - py0))
                for e, v in line
                if v is not None
            ]
            if len(pts) > 1:
                draw.line(pts, fill=color, width=3)
            for px, py in pts[-1:]:
                draw.ellipse((px - 4, py - 4, px + 4, py + 4), fill=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def render_epochs_csv(epochs: list[dict[str, Any]]) -> str:
    """Serialize epoch rows to CSV using stdlib csv with blank cells for missing/non-finite values."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(CSV_COLUMNS)
    for row in epochs:
        if not isinstance(row, dict):
            continue
        raw_epoch = row.get("epoch")
        if isinstance(raw_epoch, int) and not isinstance(raw_epoch, bool):
            epoch_cell = str(raw_epoch)
        else:
            num_epoch = _finite_float(raw_epoch)
            epoch_cell = str(int(round(num_epoch))) if num_epoch is not None else ""
        writer.writerow([epoch_cell] + [_fmt_float(row.get(col)) for col in CSV_COLUMNS[1:]])
    return buf.getvalue()


def render_markdown_report(payload: dict[str, Any]) -> str:
    """Render a concise Markdown training and multi-MCU feasibility report."""
    run = payload.get("run") if isinstance(payload.get("run"), dict) else {}
    status = payload.get("status") if isinstance(payload.get("status"), dict) else {}
    epochs = payload.get("epochs") if isinstance(payload.get("epochs"), list) else []
    best = payload.get("best") if isinstance(payload.get("best"), dict) else None
    env = payload.get("environment") if isinstance(payload.get("environment"), dict) else {}
    os_info = env.get("os") if isinstance(env.get("os"), dict) else {}
    hw_info = env.get("hardware") if isinstance(env.get("hardware"), dict) else {}
    dev_info = env.get("device") if isinstance(env.get("device"), dict) else {}
    model_info = env.get("model") if isinstance(env.get("model"), dict) else {}
    comparisons = payload.get("mcu_comparison") if isinstance(payload.get("mcu_comparison"), list) else []

    mode = "Demo (synthetic)" if payload.get("demo_mode") or run.get("demo_mode") else "Real run"
    lines = [
        "# MCU YOLO Training Report",
        "",
        "## Run Summary",
        "",
        "| Field | Value |",
        "| --- | --- |",
        f"| Run Name | {_md_text(run.get('name'))} |",
        f"| Run ID | {_md_text(run.get('id'))} |",
        f"| Architecture | {_md_text(run.get('arch'))} |",
        f"| Image Size | {_md_text(run.get('imgsz'))} |",
        f"| Target Epochs | {_md_text(run.get('target_epochs'))} |",
        f"| Epochs Recorded | {len(epochs)} |",
        f"| Status | {_md_text(status.get('state'))} ({_fmt_cell(status.get('progress_pct'), 1, '0.0')}%) |",
        f"| Mode | {mode} |",
        "",
        "## Detected Environment",
        "",
        "| Component | Details |",
        "| --- | --- |",
        f"| OS | {_md_text(os_info.get('label') or os_info.get('name'))} |",
        f"| Hardware | {_md_text(hw_info.get('label') or hw_info.get('summary') or hw_info.get('cpu'))} |",
        f"| Active Target | {_md_text(dev_info.get('name') or dev_info.get('id'))} |",
        f"| Model | {_md_text(model_info.get('label') or model_info.get('arch'))} |",
        "",
        "## Best Epoch KPIs",
        "",
    ]

    if best:
        lines.extend([
            "| Metric | Value |",
            "| --- | --- |",
            f"| Epoch | {_md_text(best.get('epoch'))} |",
            f"| Train Loss | {_fmt_cell(best.get('train_loss'), 4)} |",
            f"| Val Loss | {_fmt_cell(best.get('val_loss'), 4)} |",
            f"| Precision | {_fmt_cell(best.get('precision'), 4)} |",
            f"| Recall | {_fmt_cell(best.get('recall'), 4)} |",
            f"| F1 | {_fmt_cell(best.get('f1'), 4)} |",
            f"| mAP@0.5 | {_fmt_cell(best.get('map50'), 4)} |",
            f"| mAP@0.5:0.95 | {_fmt_cell(best.get('map5095'), 4)} |",
            f"| LR (lr0) | {_fmt_float(best.get('lr0'), 6) or '-'} |",
        ])
    else:
        lines.append("No epoch metrics recorded yet.")

    lines.extend(["", "## Multi-MCU Feasibility Table", ""])
    if comparisons:
        lines.extend([
            "| Target | Family | Source | INT8 Latency (ms) | Peak RAM (KB) | RAM % | Flash (KB) | ROM % | INT8 Status | FP32 Latency (ms) | FP32 Status |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        ])
        for item in comparisons:
            if not isinstance(item, dict):
                continue
            i8 = item.get("int8") if isinstance(item.get("int8"), dict) else {}
            f32 = item.get("float32") if isinstance(item.get("float32"), dict) else {}
            lines.append(
                "| "
                + " | ".join([
                    _md_text(item.get("name") or item.get("target_id")),
                    _md_text(item.get("family")),
                    _md_text(item.get("source")),
                    _fmt_cell(i8.get("total_latency_ms"), 1),
                    _fmt_cell(i8.get("peak_ram_kb"), 1),
                    _fmt_cell(i8.get("ram_budget_pct"), 1),
                    _fmt_cell(i8.get("flash_kb"), 1),
                    _fmt_cell(i8.get("rom_budget_pct"), 1),
                    _md_text(i8.get("budget_status") or item.get("budget_status")),
                    _fmt_cell(f32.get("total_latency_ms"), 1),
                    _md_text(f32.get("budget_status")),
                ])
                + " |"
            )
    else:
        lines.append("No MCU comparison data available.")

    return "\n".join(lines) + "\n"
