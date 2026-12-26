"""Command-line interface for mcu-yolo-training-monitor."""
from __future__ import annotations

import argparse
import math
from pathlib import Path
import sys
from typing import Sequence
import webbrowser

from mcu_yolo_monitor import __version__
from mcu_yolo_monitor.mcu_estimator import list_profiles, load_custom_profile
from mcu_yolo_monitor.telemetry import (
    detect_os,
    detect_runtimes,
    query_accelerator,
    query_host_system,
)

_SUBCOMMANDS = frozenset({"doctor", "patch-onnx", "profile-onnx", "make-calib"})


def _build_server_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mcu-train-monitor",
        description="Live YOLO training monitor with a multi-MCU latency, RAM and Flash estimator.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--demo", action="store_true", help="Run with synthetic training replay.")
    parser.add_argument(
        "--demo-profile",
        choices=("yolov5n", "yolov8n"),
        default="yolov5n",
        help="Synthetic replay profile (default: yolov5n).",
    )
    parser.add_argument(
        "--demo-speed",
        type=float,
        default=1.0,
        help="Synthetic replay speed multiplier, 0.25 to 20.0 (default: 1.0).",
    )
    parser.add_argument("--run-dir", type=Path, default=None, help="Path to a single YOLO run directory.")
    parser.add_argument("--runs-dir", type=Path, default=None, help="Directory scanned for multiple YOLO runs.")
    parser.add_argument("--epochs", type=int, default=None, help="Fallback target epoch count.")
    parser.add_argument(
        "--target",
        default="esp32-s3-n16r8",
        help="Initial MCU target profile id (default: esp32-s3-n16r8).",
    )
    parser.add_argument(
        "--profile-json",
        type=Path,
        default=None,
        help="Optional custom MCU profile JSON file.",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1).")
    parser.add_argument("--port", type=int, default=6007, help="HTTP port (default: 6007).")
    parser.add_argument(
        "--allow-lan",
        action="store_true",
        help="Allow non-loopback bind (RFC1918/private clients only).",
    )
    parser.add_argument("--no-open", action="store_true", help="Do not open a browser automatically.")
    return parser


def _run_doctor() -> int:
    os_info = detect_os()
    sys_info = query_host_system()
    gpu = query_accelerator()
    runtimes = detect_runtimes()
    profiles = list_profiles()

    cpu = sys_info.get("cpu") or {}
    ram = sys_info.get("ram") or {}
    disk = sys_info.get("storage") or {}

    print(f"mcu-yolo-training-monitor {__version__}")
    print(f"OS:       {os_info['name']} {os_info['release']} ({os_info['machine']}) | Python {os_info['python_version']}")
    cpu_cores = cpu.get("cores_logical") or "?"
    cpu_util = f"{cpu['util_pct']}%" if cpu.get("util_pct") is not None else "n/a"
    print(f"CPU:      {cpu.get('name') or 'CPU'} | {cpu_cores} logical cores | util {cpu_util}")
    ram_tot = f"{ram['total_gb']} GB" if ram.get("total_gb") is not None else "n/a"
    ram_use = f"{ram['util_pct']}%" if ram.get("util_pct") is not None else "n/a"
    print(f"RAM:      {ram_tot} total | util {ram_use}")
    disk_free = f"{disk['free_gb']} GB" if disk.get("free_gb") is not None else "n/a"
    print(f"Storage:  {disk.get('drive') or '-'} | {disk_free} free")
    gpu_name = gpu.get("name") or "CPU"
    gpu_backend = str(gpu.get("backend") or "cpu").upper()
    print(f"Accel:    {gpu_backend} | {gpu_name}")
    print("Runtimes: " + ", ".join(f"{k}={'yes' if v else 'no'}" for k, v in runtimes.items()))
    print("Targets:")
    for prof in profiles:
        print(
            f"  - {prof['id']:<16} {prof['name']:<26} "
            f"{prof['clock_mhz']:.0f} MHz | RAM {prof['ram_budget_kb']:.0f} KB | ROM {prof['rom_budget_kb']:.0f} KB"
        )
    return 0


def _delegate_onnx_tool(func_name: str, argv: list[str]) -> int:
    try:
        from mcu_yolo_monitor.tools import onnx_norm01
    except ImportError as exc:
        print(f"Error: ONNX tools module is unavailable: {exc}", file=sys.stderr)
        return 1
    func = getattr(onnx_norm01, func_name, None)
    if func is None:
        print(f"Error: missing entrypoint {func_name} in onnx_norm01", file=sys.stderr)
        return 1
    res = func(argv)
    return int(res) if isinstance(res, int) else 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for `mcu-train-monitor`, `mtm`, and `python run.py`."""
    args_list = list(sys.argv[1:] if argv is None else argv)
    if args_list and args_list[0] in _SUBCOMMANDS:
        sub, rest = args_list[0], args_list[1:]
        if sub == "doctor":
            return _run_doctor()
        if sub == "patch-onnx":
            return _delegate_onnx_tool("run_patch_cli", rest)
        if sub == "profile-onnx":
            return _delegate_onnx_tool("run_profile_cli", rest)
        return _delegate_onnx_tool("run_calib_cli", rest)

    parser = _build_server_parser()
    args = parser.parse_args(args_list)

    if args.port < 1 or args.port > 65535:
        parser.error("--port must be between 1 and 65535")
    if not (math.isfinite(args.demo_speed) and 0.25 <= args.demo_speed <= 20.0):
        parser.error("--demo-speed must be between 0.25 and 20.0")

    extra_profiles: list[dict[str, object]] = []
    if args.profile_json is not None:
        try:
            extra_profiles.append(load_custom_profile(args.profile_json))
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2

    from mcu_yolo_monitor.server import MonitorServer

    demo = bool(args.demo or (args.run_dir is None and args.runs_dir is None))
    try:
        server = MonitorServer(
            host=args.host,
            port=args.port,
            run_dir=args.run_dir,
            runs_dir=args.runs_dir,
            target_epochs=args.epochs,
            target_id=args.target,
            demo=demo,
            demo_profile=args.demo_profile,
            demo_speed=args.demo_speed,
            extra_profiles=extra_profiles,  # type: ignore[arg-type]
            allow_lan=args.allow_lan,
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    display_host = "127.0.0.1" if args.host in ("0.0.0.0", "") else args.host
    url = f"http://{display_host}:{server.server_address[1]}/"
    print(f"mcu-yolo-training-monitor serving on {url} (demo={demo}, target={args.target})")
    if not args.no_open:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping monitor server.")
    finally:
        server.server_close()
    return 0
