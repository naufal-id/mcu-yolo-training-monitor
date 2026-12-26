"""Host GPU/accelerator probing helpers (CUDA, MPS, ROCm, DirectML)."""
from __future__ import annotations

import importlib.util
import platform
import shutil
import subprocess
from typing import Any

_BACKEND_LABELS: dict[str, str] = {
    "cuda": "CUDA",
    "mps": "MPS",
    "rocm": "ROCm",
    "directml": "DirectML",
    "cpu": "CPU",
}


def _parse_float_field(raw: str) -> float | None:
    s = raw.strip()
    if not s or s.upper() in ("N/A", "[N/A]", "NONE", "[NOT SUPPORTED]"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _probe_nvidia_smi() -> dict[str, Any] | None:
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    cmd = [
        exe,
        "--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total,power.draw",
        "--format=csv,noheader,nounits",
    ]
    kwargs: dict[str, Any] = {}
    if platform.system() == "Windows":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=2.0,
            check=False,
            shell=False,
            **kwargs,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    devices: list[dict[str, Any]] = []
    for line in proc.stdout.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 6:
            continue
        devices.append({
            "backend": "cuda",
            "name": parts[0] or "NVIDIA GPU",
            "util_pct": _parse_float_field(parts[1]),
            "temp_c": _parse_float_field(parts[2]),
            "vram_used_mb": _parse_float_field(parts[3]),
            "vram_total_mb": _parse_float_field(parts[4]),
            "power_w": _parse_float_field(parts[5]),
        })
    if not devices:
        return None
    primary = devices[0]
    return {
        "available": True,
        "backend": "cuda",
        "name": primary["name"],
        "util_pct": primary["util_pct"],
        "temp_c": primary["temp_c"],
        "vram_used_mb": primary["vram_used_mb"],
        "vram_total_mb": primary["vram_total_mb"],
        "power_w": primary["power_w"],
        "accelerators": [_BACKEND_LABELS["cuda"]],
        "devices": devices,
    }


def _probe_mps_hint() -> dict[str, Any] | None:
    if platform.system() != "Darwin":
        return None
    if (platform.machine() or "").lower() in ("arm64", "aarch64"):
        name = "Apple Silicon (MPS)"
        return {
            "available": True,
            "backend": "mps",
            "name": name,
            "util_pct": None,
            "temp_c": None,
            "vram_used_mb": None,
            "vram_total_mb": None,
            "power_w": None,
            "accelerators": [_BACKEND_LABELS["mps"]],
            "devices": [{"backend": "mps", "name": name}],
        }
    return None


def _probe_rocm_or_directml() -> dict[str, Any] | None:
    rocm = shutil.which("rocm-smi")
    if rocm:
        return {
            "available": True,
            "backend": "rocm",
            "name": "AMD ROCm GPU",
            "util_pct": None,
            "temp_c": None,
            "vram_used_mb": None,
            "vram_total_mb": None,
            "power_w": None,
            "accelerators": [_BACKEND_LABELS["rocm"]],
            "devices": [{"backend": "rocm", "name": "AMD ROCm GPU"}],
        }
    if importlib.util.find_spec("torch_directml") is not None:
        return {
            "available": True,
            "backend": "directml",
            "name": "DirectML Device",
            "util_pct": None,
            "temp_c": None,
            "vram_used_mb": None,
            "vram_total_mb": None,
            "power_w": None,
            "accelerators": [_BACKEND_LABELS["directml"]],
            "devices": [{"backend": "directml", "name": "DirectML Device"}],
        }
    return None
