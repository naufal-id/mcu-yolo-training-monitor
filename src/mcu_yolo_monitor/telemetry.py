"""Cross-OS host, runtime, and accelerator telemetry with TTL caching."""
from __future__ import annotations

from collections import deque
import ctypes
import importlib.util
import os
from pathlib import Path
import platform
import shutil
import subprocess
import threading
import time
from typing import Any

try:
    import psutil  # type: ignore[import-untyped]
except ImportError:
    psutil = None

_SYS_LOCK = threading.Lock()
_SYS_CACHE: dict[str, Any] = {
    "ts": 0.0,
    "storage_ts": 0.0,
    "key": None,
    "workspace_mb": 0.0,
    "runs_mb": 0.0,
    "outputs_mb": 0.0,
    "cpu_primed": False,
    "data": None,
}
_ACCEL_LOCK = threading.Lock()
_ACCEL_CACHE: dict[str, Any] = {"ts": 0.0, "data": None}
_RUNTIME_MODULES: tuple[tuple[str, str], ...] = (
    ("psutil", "psutil"),
    ("pillow", "PIL"),
    ("numpy", "numpy"),
    ("onnx", "onnx"),
    ("onnxruntime", "onnxruntime"),
    ("torch", "torch"),
)
_BACKEND_LABELS = {
    "cuda": "CUDA",
    "mps": "MPS",
    "rocm": "ROCm",
    "directml": "DirectML",
    "cpu": "CPU",
}


def detect_os() -> dict[str, str]:
    """Return normalized host OS and Python metadata."""
    raw = platform.system()
    name = "macOS" if raw == "Darwin" else (raw or "Unknown")
    return {
        "name": name,
        "release": platform.release() or "",
        "version": platform.version() or "",
        "machine": platform.machine() or "",
        "python_version": platform.python_version(),
    }


def detect_runtimes() -> dict[str, bool]:
    """Check availability of optional runtime packages without importing heavy libs."""
    flags: dict[str, bool] = {}
    for key, mod_name in _RUNTIME_MODULES:
        try:
            flags[key] = importlib.util.find_spec(mod_name) is not None
        except (ImportError, ValueError):
            flags[key] = False
    return flags


def _folder_size_mb(root: Path | None) -> float:
    if root is None or not root.is_dir():
        return 0.0
    total = 0
    stack = [root]
    while stack:
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                for entry in it:
                    try:
                        if entry.is_symlink():
                            continue
                        if entry.is_file(follow_symlinks=False):
                            total += entry.stat(follow_symlinks=False).st_size
                        elif entry.is_dir(follow_symlinks=False):
                            stack.append(Path(entry.path))
                    except OSError:
                        continue
        except OSError:
            continue
    return round(total / (1024.0 * 1024.0), 1)


def _cpu_name_fallback() -> str:
    proc = (platform.processor() or "").strip()
    if proc:
        return proc[:80]
    if platform.system() == "Linux":
        try:
            for line in Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="replace").splitlines():
                if line.lower().startswith("model name"):
                    _, sep, val = line.partition(":")
                    if sep and val.strip():
                        return val.strip()[:80]
        except OSError:
            pass
    return platform.machine() or "CPU"


def _ram_stdlib_fallback() -> dict[str, Any]:
    sys_name = platform.system()
    if sys_name == "Windows":
        try:
            class _MemoryStatusEx(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = _MemoryStatusEx()
            stat.dwLength = ctypes.sizeof(_MemoryStatusEx)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):  # type: ignore[attr-defined]
                total = float(stat.ullTotalPhys)
                avail = float(stat.ullAvailPhys)
                used = max(0.0, total - avail)
                return {
                    "available": True,
                    "used_gb": round(used / 1e9, 2),
                    "total_gb": round(total / 1e9, 2),
                    "avail_gb": round(avail / 1e9, 2),
                    "util_pct": round((used / total) * 100.0, 1) if total > 0 else 0.0,
                }
        except Exception:
            pass
    elif sys_name == "Linux":
        try:
            vals: dict[str, float] = {}
            for line in Path("/proc/meminfo").read_text(encoding="utf-8", errors="replace").splitlines():
                parts = line.split()
                if len(parts) >= 2 and parts[0].endswith(":"):
                    vals[parts[0][:-1]] = float(parts[1]) * 1024.0
            total = vals.get("MemTotal", 0.0)
            avail = vals.get("MemAvailable", vals.get("MemFree", 0.0))
            if total > 0:
                used = max(0.0, total - avail)
                return {
                    "available": True,
                    "used_gb": round(used / 1e9, 2),
                    "total_gb": round(total / 1e9, 2),
                    "avail_gb": round(avail / 1e9, 2),
                    "util_pct": round((used / total) * 100.0, 1),
                }
        except (OSError, ValueError):
            pass
    elif sys_name == "Darwin":
        try:
            out = subprocess.check_output(
                ["sysctl", "-n", "hw.memsize"],
                text=True,
                timeout=1.5,
                stderr=subprocess.DEVNULL,
            ).strip()
            total = float(out)
            if total > 0:
                return {
                    "available": True,
                    "used_gb": None,
                    "total_gb": round(total / 1e9, 2),
                    "avail_gb": None,
                    "util_pct": None,
                }
        except Exception:
            pass
    return {"available": False, "used_gb": None, "total_gb": None, "avail_gb": None, "util_pct": None}


def _cpu_stdlib_fallback() -> dict[str, Any]:
    cores = os.cpu_count() or 0
    util: float | None = None
    if hasattr(os, "getloadavg") and cores > 0:
        try:
            load1, _, _ = os.getloadavg()
            util = round(min(100.0, max(0.0, (load1 / cores) * 100.0)), 1)
        except OSError:
            util = None
    return {
        "available": cores > 0,
        "name": _cpu_name_fallback(),
        "util_pct": util,
        "cores_logical": cores,
        "cores_physical": None,
        "freq_mhz": None,
    }


def _resolve_dir(raw: str | Path | None) -> Path | None:
    if raw is None or not str(raw).strip():
        return None
    try:
        return Path(raw).resolve()
    except OSError:
        return Path(raw)


def query_host_system(
    workspace_dir: str | Path | None = None,
    runs_dir: str | Path | None = None,
    outputs_dir: str | Path | None = None,
    ttl_s: float = 1.5,
    storage_ttl_s: float = 10.0,
) -> dict[str, Any]:
    """Query cross-OS CPU, RAM, and storage usage with TTL caching."""
    ws = _resolve_dir(workspace_dir) or Path.cwd().resolve()
    rd = _resolve_dir(runs_dir)
    od = _resolve_dir(outputs_dir)
    cache_key = (str(ws), str(rd or ""), str(od or ""))
    now = time.monotonic()

    with _SYS_LOCK:
        cached = _SYS_CACHE.get("data")
        if ttl_s > 0 and cached is not None and _SYS_CACHE.get("key") == cache_key and now < float(_SYS_CACHE.get("ts", 0.0)):
            return dict(cached)
        same_key = _SYS_CACHE.get("key") == cache_key
        need_storage = (not same_key) or now >= float(_SYS_CACHE.get("storage_ts", 0.0))
        workspace_mb = float(_SYS_CACHE.get("workspace_mb", 0.0)) if same_key else 0.0
        runs_mb = float(_SYS_CACHE.get("runs_mb", 0.0)) if same_key else 0.0
        outputs_mb = float(_SYS_CACHE.get("outputs_mb", 0.0)) if same_key else 0.0

    if need_storage:
        runs_mb = _folder_size_mb(rd)
        outputs_mb = _folder_size_mb(od)
        workspace_mb = round(runs_mb + outputs_mb, 1) if (rd or od) else _folder_size_mb(ws)

    cpu_info: dict[str, Any] = {}
    ram_info: dict[str, Any] = {}
    if psutil is not None:
        try:
            with _SYS_LOCK:
                primed = bool(_SYS_CACHE.get("cpu_primed", False))
                if not primed:
                    _SYS_CACHE["cpu_primed"] = True
            raw_cpu = float(psutil.cpu_percent(interval=None))
            cpu_pct = round(raw_cpu, 1) if primed else None
            freq = psutil.cpu_freq()
            cpu_info = {
                "available": True,
                "name": _cpu_name_fallback(),
                "util_pct": cpu_pct,
                "cores_logical": int(psutil.cpu_count(logical=True) or 0),
                "cores_physical": int(psutil.cpu_count(logical=False) or 0) or None,
                "freq_mhz": round(float(freq.current), 0) if freq else None,
            }
            vm = psutil.virtual_memory()
            ram_info = {
                "available": True,
                "used_gb": round(float(vm.used) / 1e9, 2),
                "total_gb": round(float(vm.total) / 1e9, 2),
                "avail_gb": round(float(vm.available) / 1e9, 2),
                "util_pct": round(float(vm.percent), 1),
            }
        except Exception:
            cpu_info = {}
            ram_info = {}

    if not cpu_info:
        cpu_info = _cpu_stdlib_fallback()
    if not ram_info:
        ram_info = _ram_stdlib_fallback()

    storage_info: dict[str, Any] = {
        "available": False,
        "path": str(ws),
        "drive": ws.drive or str(ws),
        "used_gb": None,
        "free_gb": None,
        "total_gb": None,
        "util_pct": None,
        "workspace_mb": workspace_mb,
        "runs_mb": runs_mb,
        "outputs_mb": outputs_mb,
    }
    try:
        anchor = ws if ws.exists() else Path.cwd().resolve()
        du = shutil.disk_usage(str(anchor))
        used_pct = (du.used / du.total * 100.0) if du.total > 0 else 0.0
        storage_info = {
            "available": True,
            "path": str(anchor),
            "drive": anchor.drive or str(anchor),
            "used_gb": round(du.used / 1e9, 1),
            "free_gb": round(du.free / 1e9, 1),
            "total_gb": round(du.total / 1e9, 1),
            "util_pct": round(used_pct, 1),
            "workspace_mb": workspace_mb,
            "runs_mb": runs_mb,
            "outputs_mb": outputs_mb,
        }
    except OSError:
        pass

    result = {
        "available": bool(cpu_info.get("available") or ram_info.get("available") or storage_info.get("available")),
        "cpu": cpu_info,
        "ram": ram_info,
        "storage": storage_info,
        "workspace_mb": workspace_mb,
        "runs_mb": runs_mb,
        "outputs_mb": outputs_mb,
    }
    done = time.monotonic()
    with _SYS_LOCK:
        _SYS_CACHE["ts"] = done + max(0.0, float(ttl_s))
        _SYS_CACHE["key"] = cache_key
        if need_storage:
            _SYS_CACHE["storage_ts"] = done + max(1.0, float(storage_ttl_s))
            _SYS_CACHE["workspace_mb"] = workspace_mb
            _SYS_CACHE["runs_mb"] = runs_mb
            _SYS_CACHE["outputs_mb"] = outputs_mb
        _SYS_CACHE["data"] = dict(result)
    return result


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


def query_accelerator(ttl_s: float = 2.0) -> dict[str, Any]:
    """Detect host accelerator (CUDA, MPS, ROCm, DirectML, or CPU fallback) with TTL cache."""
    now = time.monotonic()
    with _ACCEL_LOCK:
        cached = _ACCEL_CACHE.get("data")
        if ttl_s > 0 and cached is not None and now < float(_ACCEL_CACHE.get("ts", 0.0)):
            return dict(cached)

    detected = _probe_nvidia_smi() or _probe_mps_hint() or _probe_rocm_or_directml()
    if detected is None:
        detected = {
            "available": False,
            "backend": "cpu",
            "name": "CPU",
            "util_pct": None,
            "temp_c": None,
            "vram_used_mb": None,
            "vram_total_mb": None,
            "power_w": None,
            "accelerators": [_BACKEND_LABELS["cpu"]],
            "devices": [],
        }

    done = time.monotonic()
    with _ACCEL_LOCK:
        _ACCEL_CACHE["ts"] = done + max(0.0, float(ttl_s))
        _ACCEL_CACHE["data"] = dict(detected)
    return dict(detected)


class TelemetryHistory:
    """Thread-safe ring buffer holding up to `maxlen` host telemetry samples."""

    def __init__(self, maxlen: int = 120) -> None:
        self._lock = threading.Lock()
        self._buf: deque[dict[str, Any]] = deque(maxlen=max(1, int(maxlen)))
        self._last_ts = 0.0

    def record(
        self,
        sys_info: dict[str, Any],
        gpu_info: dict[str, Any],
        min_interval_s: float = 0.9,
    ) -> list[dict[str, Any]]:
        """Append a sample if `min_interval_s` elapsed and return the buffered list."""
        now = time.monotonic()
        cpu = (sys_info or {}).get("cpu") or {}
        ram = (sys_info or {}).get("ram") or {}
        disk = (sys_info or {}).get("storage") or {}
        gpu = gpu_info or {}

        vram_pct: float | None = None
        if gpu.get("available"):
            vu = gpu.get("vram_used_mb")
            vt = gpu.get("vram_total_mb")
            if isinstance(vu, (int, float)) and isinstance(vt, (int, float)) and vt > 0:
                vram_pct = round(float(vu) / float(vt) * 100.0, 1)

        sample = {
            "ts": time.strftime("%H:%M:%S"),
            "cpu_pct": float(cpu["util_pct"]) if cpu.get("available") and cpu.get("util_pct") is not None else None,
            "ram_pct": float(ram["util_pct"]) if ram.get("available") and ram.get("util_pct") is not None else None,
            "ram_used_gb": float(ram["used_gb"]) if ram.get("available") and ram.get("used_gb") is not None else None,
            "disk_pct": float(disk["util_pct"]) if disk.get("available") and disk.get("util_pct") is not None else None,
            "disk_used_gb": float(disk["used_gb"]) if disk.get("available") and disk.get("used_gb") is not None else None,
            "gpu_pct": float(gpu["util_pct"]) if gpu.get("available") and gpu.get("util_pct") is not None else None,
            "gpu_temp_c": float(gpu["temp_c"]) if gpu.get("available") and gpu.get("temp_c") is not None else None,
            "gpu_vram_pct": vram_pct,
            "gpu_power_w": float(gpu["power_w"]) if gpu.get("available") and gpu.get("power_w") is not None else None,
        }
        with self._lock:
            if not self._buf or (now - self._last_ts) >= max(0.0, float(min_interval_s)):
                self._buf.append(sample)
                self._last_ts = now
            return list(self._buf)

    def snapshot(self) -> list[dict[str, Any]]:
        """Return a shallow copy of current buffered samples."""
        with self._lock:
            return list(self._buf)


def build_environment(
    os_info: dict[str, Any],
    sys_info: dict[str, Any],
    gpu_info: dict[str, Any],
    run_info: dict[str, Any] | None,
    mcu_profile: dict[str, Any] | None,
) -> dict[str, dict[str, Any]]:
    """Build the 4-key Environment Strip contract: os, hardware, device, model."""
    os_d = os_info or {}
    cpu = (sys_info or {}).get("cpu") or {}
    ram = (sys_info or {}).get("ram") or {}
    gpu = gpu_info or {}
    run = run_info or {}
    mcu = mcu_profile or {}

    backend = str(gpu.get("backend") or "cpu").lower()
    accels = list(gpu.get("accelerators") or [_BACKEND_LABELS.get(backend, "CPU")])

    run_dir_str = str(run.get("run_dir") or "")
    fallback_name = run_dir_str.split(":", 1)[1] if run_dir_str.startswith("demo:") else (
        Path(run_dir_str).name if run_dir_str else "-"
    )

    return {
        "os": {
            "name": str(os_d.get("name") or ""),
            "release": str(os_d.get("release") or ""),
            "version": str(os_d.get("version") or ""),
            "machine": str(os_d.get("machine") or ""),
            "python_version": str(os_d.get("python_version") or ""),
        },
        "hardware": {
            "cpu_name": str(cpu.get("name") or ""),
            "cpu_cores_logical": cpu.get("cores_logical"),
            "cpu_cores_physical": cpu.get("cores_physical"),
            "cpu_freq_mhz": cpu.get("freq_mhz"),
            "ram_total_gb": ram.get("total_gb"),
            "ram_available_gb": ram.get("avail_gb"),
            "accelerators": accels,
            "accelerator": accels[0] if accels else "CPU",
            "gpu_name": str(gpu.get("name") or "") if gpu.get("available") else "",
            "gpu_temp_c": gpu.get("temp_c") if gpu.get("available") else None,
            "vram_used_mb": gpu.get("vram_used_mb") if gpu.get("available") else None,
            "vram_total_mb": gpu.get("vram_total_mb") if gpu.get("available") else None,
        },
        "device": {
            "id": str(mcu.get("id") or ""),
            "name": str(mcu.get("name") or ""),
            "family": str(mcu.get("family") or ""),
            "clock_mhz": mcu.get("clock_mhz"),
            "sram_kb": mcu.get("sram_kb"),
            "psram_kb": mcu.get("psram_kb"),
            "ram_budget_kb": mcu.get("ram_budget_kb"),
            "rom_budget_kb": mcu.get("rom_budget_kb"),
            "budget_status": str(mcu.get("budget_status") or ""),
        },
        "model": {
            "name": str(run.get("name") or fallback_name),
            "arch": str(run.get("arch") or "unknown"),
            "imgsz": run.get("imgsz"),
            "epochs_done": int(run.get("epochs_done") or 0),
            "target_epochs": int(run.get("target_epochs") or 0),
            "state": str(run.get("state") or "waiting"),
            "demo_mode": bool(run.get("demo_mode")),
        },
    }
