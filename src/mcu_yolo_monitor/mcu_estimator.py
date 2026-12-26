"""Multi-MCU latency, RAM and Flash estimator for YOLO models.

Numbers come from, in priority order: a measured Edge Impulse style
`ei_profile.json`, an `onnx_profile.json` (params, MACs, activations), or
analytical scaling from a YOLOv5n v6.2 baseline at 96x96. Built-in throughput
figures are rough planning values, not vendor benchmarks. Replace them with a
custom profile JSON (`--profile-json`) or a measured `ei_profile.json`.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

BASE_IMGSZ = 96
BASE_PARAMS = 1763224
BASE_CONV_MACS = 46540800
BASE_PEAK_ACT_ELEMS = 110592
BASE_DSP_MS = 15.0
FP32_LATENCY_RATIO = 3.4
WARN_FRACTION = 0.80
MAX_JSON_BYTES = 256 * 1024
_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,47}$")

SOURCE_LABELS = {
    "ei_profile": "Measured profile (ei_profile.json)",
    "onnx_profile": "Analytical estimate from onnx_profile.json",
    "analytical": "Analytical preview (YOLOv5n baseline scaling)",
}

BUILTIN_PROFILES: tuple[dict[str, Any], ...] = (
    {
        "id": "esp32-s3-n16r8", "name": "ESP32-S3 N16R8", "family": "Xtensa LX7",
        "clock_mhz": 240, "sram_kb": 328.5, "psram_kb": 8192,
        "ram_budget_kb": 4096, "rom_budget_kb": 4096,
        "macs_per_ms_int8": 20000, "macs_per_ms_fp32": 5900,
        "simd_note": "ESP-NN vector instructions", "dsp_ms_base": 15.0,
    },
    {
        "id": "esp32-cam", "name": "ESP32-CAM (AI Thinker)", "family": "Xtensa LX6",
        "clock_mhz": 240, "sram_kb": 320, "psram_kb": 4096,
        "ram_budget_kb": 3072, "rom_budget_kb": 3072,
        "macs_per_ms_int8": 6000, "macs_per_ms_fp32": 2500,
        "simd_note": "No SIMD, single FPU", "dsp_ms_base": 22.0,
    },
    {
        "id": "stm32h7", "name": "STM32H7 (Cortex-M7)", "family": "Cortex-M7",
        "clock_mhz": 480, "sram_kb": 864, "psram_kb": 0,
        "ram_budget_kb": 864, "rom_budget_kb": 2048,
        "macs_per_ms_int8": 60000, "macs_per_ms_fp32": 20000,
        "simd_note": "CMSIS-NN DSP extensions, double-precision FPU", "dsp_ms_base": 6.0,
    },
    {
        "id": "rp2040", "name": "Raspberry Pi RP2040", "family": "Cortex-M0+",
        "clock_mhz": 133, "sram_kb": 264, "psram_kb": 0,
        "ram_budget_kb": 200, "rom_budget_kb": 2048,
        "macs_per_ms_int8": 3000, "macs_per_ms_fp32": 300,
        "simd_note": "No SIMD, no FPU (software float)", "dsp_ms_base": 40.0,
    },
    {
        "id": "cortex-m55-u55", "name": "Cortex-M55 + Ethos-U55", "family": "Cortex-M55 + NPU",
        "clock_mhz": 400, "sram_kb": 2048, "psram_kb": 0,
        "ram_budget_kb": 2048, "rom_budget_kb": 4096,
        "macs_per_ms_int8": 4000000, "macs_per_ms_fp32": 150000,
        "simd_note": "Helium MVE + Ethos-U55 128 MAC/cycle (int8 only on NPU)", "dsp_ms_base": 2.0,
    },
    {
        "id": "rpi-zero2w", "name": "Raspberry Pi Zero 2 W", "family": "Cortex-A53 x4",
        "clock_mhz": 1000, "sram_kb": 524288, "psram_kb": 0,
        "ram_budget_kb": 262144, "rom_budget_kb": 524288,
        "macs_per_ms_int8": 800000, "macs_per_ms_fp32": 400000,
        "simd_note": "NEON, TFLite XNNPACK (sram_kb is total system RAM)", "dsp_ms_base": 1.5,
    },
)

_NUMERIC_FIELDS = (
    "clock_mhz", "sram_kb", "psram_kb", "ram_budget_kb", "rom_budget_kb",
    "macs_per_ms_int8", "macs_per_ms_fp32", "dsp_ms_base",
)
_POSITIVE_FIELDS = ("ram_budget_kb", "rom_budget_kb", "macs_per_ms_int8", "macs_per_ms_fp32")


def _num(value: Any, default: float | None = None) -> float | None:
    """Return a finite float or `default` (bools and NaN/inf rejected)."""
    if isinstance(value, bool) or value is None:
        return default
    try:
        out = float(value)
    except (TypeError, ValueError):
        return default
    return out if out == out and out not in (float("inf"), float("-inf")) else default


def _read_json(path: Path) -> dict[str, Any]:
    """Read a small JSON object, returning {} on any problem."""
    try:
        if not path.is_file() or path.stat().st_size > MAX_JSON_BYTES:
            return {}
        obj = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return obj if isinstance(obj, dict) else {}


def _normalize_profile(raw: dict[str, Any]) -> dict[str, Any]:
    """Validate a profile dict and fill optional fields. Raises ValueError."""
    pid = str(raw.get("id", "")).strip().lower()
    if not _ID_RE.match(pid):
        raise ValueError("profile 'id' must match [a-z0-9][a-z0-9_.-]{0,47}")
    out: dict[str, Any] = {
        "id": pid,
        "name": str(raw.get("name") or pid)[:80],
        "family": str(raw.get("family") or "Custom")[:60],
        "simd_note": str(raw.get("simd_note") or "")[:160],
    }
    for key in _NUMERIC_FIELDS:
        val = _num(raw.get(key))
        if val is None:
            if key in _POSITIVE_FIELDS:
                raise ValueError(f"profile field '{key}' is required and must be a number")
            val = 0.0
        if val < 0 or (key in _POSITIVE_FIELDS and val <= 0):
            raise ValueError(f"profile field '{key}' must be positive")
        out[key] = val
    if out["macs_per_ms_fp32"] <= 0:
        out["macs_per_ms_fp32"] = out["macs_per_ms_int8"] / FP32_LATENCY_RATIO
    return out


def load_custom_profile(json_path: str | Path) -> dict[str, Any]:
    """Load and validate one custom MCU profile from a JSON file."""
    path = Path(json_path)
    try:
        if path.stat().st_size > MAX_JSON_BYTES:
            raise ValueError(f"profile file too large: {path}")
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as exc:
        raise ValueError(f"cannot read profile file {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError("profile JSON must be an object")
    return _normalize_profile(raw)


def list_profiles(extra_profiles: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Built-in profiles followed by custom ones (a custom id replaces a built-in id)."""
    merged: dict[str, dict[str, Any]] = {p["id"]: dict(p) for p in BUILTIN_PROFILES}
    for extra in extra_profiles or []:
        try:
            norm = _normalize_profile(extra)
        except (ValueError, AttributeError):
            continue
        merged[norm["id"]] = norm
    return list(merged.values())


def get_profile(target_id: str, extra_profiles: list[dict[str, Any]] | None = None) -> dict[str, Any] | None:
    """Return one profile dict by id, or None."""
    wanted = str(target_id or "").strip().lower()
    for prof in list_profiles(extra_profiles):
        if prof["id"] == wanted:
            return prof
    return None


def _status(ram_pct: float, rom_pct: float) -> str:
    worst = max(ram_pct, rom_pct)
    if worst > 100.0:
        return "EXCEEDS"
    return "WARN" if worst > WARN_FRACTION * 100.0 else "PASS"


def _variant(prof: dict[str, Any], nn_ms: float, dsp_ms: float, ram_kb: float, flash_kb: float) -> dict[str, Any]:
    ram_pct = round(ram_kb / prof["ram_budget_kb"] * 100.0, 1)
    rom_pct = round(flash_kb / prof["rom_budget_kb"] * 100.0, 1)
    sram = float(prof["sram_kb"])
    return {
        "nn_latency_ms": round(nn_ms, 1),
        "dsp_latency_ms": round(dsp_ms, 1),
        "total_latency_ms": round(nn_ms + dsp_ms, 1),
        "peak_ram_kb": round(ram_kb, 1),
        "flash_kb": round(flash_kb, 1),
        "ram_budget_pct": ram_pct,
        "rom_budget_pct": rom_pct,
        "fits_ram_budget": ram_kb <= prof["ram_budget_kb"],
        "fits_rom_budget": flash_kb <= prof["rom_budget_kb"],
        "fits_internal_sram": ram_kb <= sram,
        "needs_psram": ram_kb > sram and prof["psram_kb"] > 0,
        "budget_status": _status(ram_pct, rom_pct),
    }


def _ei_matches(ei: dict[str, Any], prof: dict[str, Any]) -> bool:
    """Accept an ei_profile only when it does not name a different target."""
    declared = str(ei.get("target_id") or "").strip().lower()
    if declared:
        return declared == prof["id"]
    squash = lambda s: re.sub(r"[^a-z0-9]", "", str(s).lower())  # noqa: E731
    device = squash(ei.get("custom_device_name") or "")
    if not device:
        return True
    return device in (squash(prof["id"]), squash(prof["name"])) or squash(prof["name"]).startswith(device)


def estimate_for_target(
    target_id: str,
    run_dir: str | Path | None = None,
    imgsz: int = BASE_IMGSZ,
    onnx_profile: dict[str, Any] | None = None,
    ei_profile: dict[str, Any] | None = None,
    extra_profiles: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Estimate int8 and float32 latency, RAM and Flash for one MCU target."""
    prof = get_profile(target_id, extra_profiles)
    if prof is None:
        raise ValueError(f"unknown MCU target: {target_id!r}")

    run_path = Path(run_dir) if run_dir else None
    onnx = onnx_profile if isinstance(onnx_profile, dict) else (_read_json(run_path / "onnx_profile.json") if run_path else {})
    explicit_ei = isinstance(ei_profile, dict) and bool(ei_profile)
    ei = ei_profile if explicit_ei else (_read_json(run_path / "ei_profile.json") if run_path else {})
    if ei and not explicit_ei and not _ei_matches(ei, prof):
        ei = {}
    if ei and not (isinstance(ei.get("int8"), dict) or isinstance(ei.get("float32"), dict)):
        ei = {}

    size = int(_num(onnx.get("img_size"), None) or _num(imgsz, BASE_IMGSZ) or BASE_IMGSZ)
    size = max(8, min(size, 4096))
    scale = (size / BASE_IMGSZ) ** 2
    params = int(_num(onnx.get("total_params"), BASE_PARAMS) or BASE_PARAMS)
    macs = int(_num(onnx.get("conv_macs"), None) or round(BASE_CONV_MACS * scale * params / BASE_PARAMS))
    peak_elems = int(_num(onnx.get("peak_pair_act_elems"), None) or round(BASE_PEAK_ACT_ELEMS * scale))
    onnx_bytes = int(_num(onnx.get("onnx_bytes"), None) or round(params * 4.02))
    int8_w_kb = _num(onnx.get("int8_weights_kb"), None) or round(params / 1024.0, 1)
    fp32_w_kb = _num(onnx.get("fp32_weights_kb"), None) or round(params * 4.0 / 1024.0, 1)

    dsp_ms = float(prof["dsp_ms_base"]) * scale
    nn_i8 = macs / prof["macs_per_ms_int8"]
    nn_f32 = macs / prof["macs_per_ms_fp32"]
    ram_i8 = peak_elems / 1024.0 * 2.8 + 48.0
    ram_f32 = peak_elems * 4.0 / 1024.0 * 2.8 + 64.0
    flash_i8 = int8_w_kb + 150.0
    flash_f32 = fp32_w_kb + 150.0

    if ei:
        i8, f32 = ei.get("int8") or {}, ei.get("float32") or {}
        pick = lambda d, k, fb: _num(d.get(k), fb) if isinstance(d, dict) else fb  # noqa: E731
        res_i8 = _variant(
            prof, pick(i8, "nn_latency_ms", nn_i8), pick(i8, "dsp_latency_ms", dsp_ms),
            pick(i8, "peak_ram_kb", ram_i8), pick(i8, "flash_kb", flash_i8),
        )
        res_f32 = _variant(
            prof, pick(f32, "nn_latency_ms", nn_f32), pick(f32, "dsp_latency_ms", dsp_ms),
            pick(f32, "peak_ram_kb", ram_f32), pick(f32, "flash_kb", flash_f32),
        )
        source = "ei_profile"
    else:
        res_i8 = _variant(prof, nn_i8, dsp_ms, ram_i8, flash_i8)
        res_f32 = _variant(prof, nn_f32, dsp_ms, ram_f32, flash_f32)
        source = "onnx_profile" if onnx else "analytical"

    return {
        "target_id": prof["id"],
        "target": dict(prof),
        "source": source,
        "source_label": SOURCE_LABELS[source],
        "has_onnx_profile": bool(onnx),
        "budget_status": res_i8["budget_status"],
        "budget": {
            "ram_kb": prof["ram_budget_kb"],
            "rom_kb": prof["rom_budget_kb"],
            "internal_sram_kb": prof["sram_kb"],
            "psram_kb": prof["psram_kb"],
        },
        "int8": res_i8,
        "float32": res_f32,
        "model_stats": {
            "imgsz": size,
            "params": params,
            "macs_m": round(macs / 1e6, 2),
            "onnx_mb": round(onnx_bytes / (1024.0 * 1024.0), 2),
        },
    }


def estimate_all_targets(
    run_dir: str | Path | None = None,
    imgsz: int = BASE_IMGSZ,
    onnx_profile: dict[str, Any] | None = None,
    ei_profile: dict[str, Any] | None = None,
    extra_profiles: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Evaluate estimate_for_target across every built-in and custom MCU profile."""
    results: list[dict[str, Any]] = []
    for prof in list_profiles(extra_profiles):
        est = estimate_for_target(
            prof["id"],
            run_dir=run_dir,
            imgsz=imgsz,
            onnx_profile=onnx_profile,
            ei_profile=ei_profile,
            extra_profiles=extra_profiles,
        )
        results.append({
            "target_id": est["target_id"],
            "name": prof["name"],
            "family": prof["family"],
            "clock_mhz": prof["clock_mhz"],
            "source": est["source"],
            "budget_status": est["budget_status"],
            "int8": dict(est["int8"]),
            "float32": {
                "total_latency_ms": est["float32"]["total_latency_ms"],
                "budget_status": est["float32"]["budget_status"],
            },
        })
    return results
