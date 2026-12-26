"""Hardened loopback HTTP server for the MCU YOLO training monitor dashboard."""

from __future__ import annotations

import ipaddress
import json
import math
import re
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

from . import chart_export, mcu_estimator, parsers, telemetry

MAX_BODY_BYTES = 16 * 1024
MAX_DRAIN_BYTES = 64 * 1024
MAX_ARTIFACT_BYTES = 25 * 1024 * 1024
MIN_DEMO_SPEED = 0.25
MAX_DEMO_SPEED = 20.0
LOOPBACK_NAMES = ("127.0.0.1", "localhost", "::1")
DEMO_PROFILES = ("yolov5n", "yolov8n")
DEFAULT_WEB_DIR = Path(__file__).resolve().parent / "web"
RUN_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
PINNED_RUN_ID = "pinned"

STATIC_WHITELIST: dict[str, str] = {
    "styles.css": "text/css; charset=utf-8",
    "i18n.js": "application/javascript; charset=utf-8",
    "charts.js": "application/javascript; charset=utf-8",
    "app.js": "application/javascript; charset=utf-8",
}
_PNG = "image/png"
ARTIFACT_WHITELIST: dict[str, str] = dict(parsers.ARTIFACT_WHITELIST)
CSP_HEADER = (
    "default-src 'self'; img-src 'self' data: blob:; style-src 'self'; "
    "script-src 'self'; connect-src 'self'; object-src 'none'; "
    "base-uri 'none'; frame-ancestors 'none'"
)
_render_chart = chart_export.render_chart_png


class _PayloadTooLarge(ValueError):
    """Raised when a POST body exceeds MAX_BODY_BYTES."""


class _HttpError(Exception):
    """Carries an HTTP status and JSON error message out of request handling."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


def _clamp_speed(value: float) -> float:
    return max(MIN_DEMO_SPEED, min(MAX_DEMO_SPEED, float(value)))


def _client_allowed(client_ip: str, allow_lan: bool) -> bool:
    """Loopback is always allowed; RFC1918/private ranges only with allow_lan."""
    try:
        addr = ipaddress.ip_address(client_ip.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        addr = addr.ipv4_mapped
    if addr.is_loopback:
        return True
    return bool(allow_lan and addr.is_private and not addr.is_link_local and not addr.is_unspecified)


def _split_host_port(netloc: str) -> tuple[str, str]:
    """Split a Host header or URL netloc into (lowercase host, port or '')."""
    raw = netloc.strip().lower()
    if raw.startswith("["):
        end = raw.find("]")
        return (raw, "") if end < 0 else (raw[1:end], raw[end + 2:] if raw[end + 1:end + 2] == ":" else "")
    if raw.count(":") == 1:
        host, _, port = raw.partition(":")
        return host, port
    return raw, ""


def _host_allowed(host: str, allow_lan: bool) -> bool:
    """DNS rebinding guard: only loopback names, or private IP/own hostname with allow_lan."""
    if host in LOOPBACK_NAMES:
        return True
    if not allow_lan:
        return False
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        own = socket.gethostname().lower()
        return host in (own, f"{own}.local")
    return addr.is_private or addr.is_loopback


def _mime_ok(content_type: str) -> bool:
    return content_type.split(";", 1)[0].strip().lower() == "application/json"


def _strip_paths(entry: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in entry.items() if k not in ("path", "run_dir")}


class _ActiveState:
    """Thread-safe mutable selection: run directory, demo profile, speed, MCU target, history."""

    def __init__(
        self, run_dir: Path | None, demo: bool, demo_profile: str,
        target_id: str, target_epochs: int | None, demo_speed: float = 1.0,
    ) -> None:
        self._lock = threading.RLock()
        self.history = telemetry.TelemetryHistory()
        self.pinned_dir = self.run_dir = run_dir
        self.run_id = PINNED_RUN_ID if run_dir is not None else None
        self.demo_mode = bool(demo)
        self.demo_profile = demo_profile
        self.demo_speed = _clamp_speed(demo_speed)
        self.target_id = target_id
        self.target_epochs = target_epochs
        self.simulator: Any = self._new_sim(demo_profile) if demo else None

    def _new_sim(self, profile: str) -> Any:
        try:
            return parsers.DemoRunSimulator(
                profile=profile, target_epochs=self.target_epochs, speed_multiplier=self.demo_speed
            )
        except TypeError:
            sim = parsers.DemoRunSimulator(profile=profile, target_epochs=self.target_epochs)
            if hasattr(sim, "set_speed"):
                sim.set_speed(self.demo_speed)
            return sim

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            sim = self.simulator
            speed = float(getattr(sim, "speed_multiplier", self.demo_speed)) if (self.demo_mode and sim is not None) else self.demo_speed
            return {
                "run_dir": self.run_dir, "run_id": self.run_id, "demo_mode": self.demo_mode,
                "demo_profile": self.demo_profile, "demo_speed": speed,
                "target_id": self.target_id, "simulator": sim,
            }

    def set_demo(self, profile: str) -> None:
        with self._lock:
            self.simulator = self._new_sim(profile)
            self.demo_mode, self.demo_profile = True, profile
            self.run_dir, self.run_id = None, f"demo-{profile}"

    def set_run(self, run_dir: Path | None, run_id: str | None) -> None:
        with self._lock:
            self.simulator, self.demo_mode = None, False
            self.run_dir, self.run_id = run_dir, run_id

    def set_target(self, target_id: str) -> None:
        with self._lock:
            self.target_id = target_id

    def control_demo(self, action: Any, speed: Any = None) -> dict[str, Any]:
        with self._lock:
            if not self.demo_mode or self.simulator is None:
                raise _HttpError(400, "Demo controls require demo mode")
            sim = self.simulator
            if action == "restart":
                sim.restart()
            elif action == "finish":
                sim.jump_to_end()
            elif action == "speed":
                if isinstance(speed, bool) or not isinstance(speed, (int, float)) or not math.isfinite(speed):
                    raise _HttpError(400, "speed must be a finite number between 0.25 and 20.0")
                val = float(speed)
                if val < MIN_DEMO_SPEED or val > MAX_DEMO_SPEED:
                    raise _HttpError(400, "speed must be between 0.25 and 20.0")
                self.demo_speed = float(sim.set_speed(val))
            else:
                raise _HttpError(400, "action must be one of: restart, finish, speed")
            return {"ok": True, "action": action, "demo_speed": float(sim.speed_multiplier)}


class _Handler(BaseHTTPRequestHandler):
    server: "MonitorServer"
    timeout = 5.0
    protocol_version = "HTTP/1.1"
    server_version = "mtm"
    sys_version = ""

    def log_message(self, fmt: str, *args: Any) -> None:
        return

    def _send(
        self, code: int, ctype: str, data: bytes, cache: str = "no-store",
        head: bool = False, extra_headers: dict[str, str] | None = None,
    ) -> None:
        self.send_response(code)
        for k, v in (
            ("Content-Type", ctype), ("Content-Length", str(len(data))),
            ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"),
            ("Referrer-Policy", "no-referrer"), ("Cross-Origin-Resource-Policy", "same-origin"),
            ("Permissions-Policy", "camera=(), microphone=(), geolocation=()"),
            ("Content-Security-Policy", CSP_HEADER), ("Cache-Control", cache),
        ):
            self.send_header(k, v)
        if extra_headers:
            for key, val in extra_headers.items():
                self.send_header(key, val)
        if self.close_connection:
            self.send_header("Connection", "close")
        self.end_headers()
        if not head:
            self.wfile.write(data)

    def _json(self, code: int, obj: Any, head: bool = False) -> None:
        payload = json.dumps(obj, ensure_ascii=False, allow_nan=False, default=str).encode("utf-8")
        self._send(code, "application/json; charset=utf-8", payload, head=head)

    def _drain_body(self) -> None:
        """Read and discard a bounded request body so Windows clients see the response, not a TCP RST."""
        raw = self.headers.get("Content-Length", "0")
        remaining = min(int(raw) if raw.isascii() and raw.isdigit() else 0, MAX_DRAIN_BYTES)
        while remaining > 0:
            chunk = self.rfile.read(min(remaining, 8192))
            if not chunk:
                break
            remaining -= len(chunk)

    def _guard(self, post: bool) -> None:
        client_ip = self.client_address[0] if self.client_address else ""
        allow_lan = self.server.allow_lan
        if not _client_allowed(client_ip, allow_lan):
            raise _HttpError(403, "Client address not permitted")
        host, port = _split_host_port(self.headers.get("Host", ""))
        if not host or not _host_allowed(host, allow_lan):
            raise _HttpError(403, "Host header rejected")
        if not post:
            return
        origin = self.headers.get("Origin")
        if origin is not None:
            parts = urlsplit(origin.strip())
            o_host, o_port = _split_host_port(parts.netloc)
            eff_o_port = o_port or ("443" if parts.scheme == "https" else "80")
            if parts.scheme not in ("http", "https") or o_host != host or eff_o_port != (port or "80"):
                raise _HttpError(403, "Cross-origin request rejected")
        if not _mime_ok(self.headers.get("Content-Type", "")):
            raise _HttpError(415, "Content-Type must be application/json")

    def _read_json(self) -> dict[str, Any]:
        raw_len = self.headers.get("Content-Length", "0")
        if not (raw_len.isascii() and raw_len.isdigit()):
            raise _HttpError(400, "Invalid Content-Length header")
        length = int(raw_len)
        if length > MAX_BODY_BYTES:
            raise _PayloadTooLarge("Request body exceeds 16 KB limit")
        raw = self.rfile.read(length) if length else b"{}"
        try:
            obj = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            raise _HttpError(400, "Body is not valid JSON") from exc
        if not isinstance(obj, dict):
            raise _HttpError(400, "JSON body must be an object")
        return obj

    def _dispatch(self, method: str) -> None:
        head, post = method == "HEAD", method == "POST"
        try:
            try:
                self._guard(post)
            except _HttpError:
                if post:
                    self._drain_body()
                    self.close_connection = True
                raise
            path = urlsplit(self.path).path
            self._handle_post(path) if post else self._handle_get(path, head)
        except _PayloadTooLarge as exc:
            self._drain_body()
            self.close_connection = True
            self._json(413, {"error": str(exc)})
        except _HttpError as exc:
            self._json(exc.status, {"error": exc.message}, head=head)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            self.close_connection = True
        except Exception:
            self._json(500, {"error": "Internal server error"}, head=head)

    def do_GET(self) -> None:  # noqa: N802
        self._dispatch("GET")

    def do_HEAD(self) -> None:  # noqa: N802
        self._dispatch("HEAD")

    def do_POST(self) -> None:  # noqa: N802
        self._dispatch("POST")

    def _handle_get(self, path: str, head: bool) -> None:
        srv = self.server
        if path in ("/", "/index.html"):
            return self._send_file(srv.web_dir / "index.html", "text/html; charset=utf-8", srv.web_dir, head)
        if path.startswith("/static/"):
            name = unquote(path[len("/static/"):])
            ctype = STATIC_WHITELIST.get(name)
            if ctype is None:
                raise _HttpError(404, "Not found")
            return self._send_file(srv.web_dir / name, ctype, srv.web_dir, head, cache="no-cache")
        if path == "/api/metrics":
            return self._json(200, srv.build_metrics(), head)
        if path == "/api/system":
            return self._json(200, srv.build_system(), head)
        if path == "/api/runs":
            return self._json(200, srv.build_runs(), head)
        if path == "/api/chart.png":
            return self._send_chart(head)
        if path == "/api/export.csv":
            data = chart_export.render_epochs_csv(srv.build_metrics()["epochs"]).encode("utf-8")
            return self._send(200, "text/csv; charset=utf-8", data, head=head,
                              extra_headers={"Content-Disposition": 'attachment; filename="epochs.csv"'})
        if path == "/api/report.md":
            data = chart_export.render_markdown_report(srv.build_metrics()).encode("utf-8")
            return self._send(200, "text/markdown; charset=utf-8", data, head=head,
                              extra_headers={"Content-Disposition": 'attachment; filename="training_report.md"'})
        if path == "/api/compare":
            rid = parse_qs(urlsplit(self.path).query).get("run_id", [""])[0]
            return self._json(200, srv.get_compare_run(rid), head)
        if path.startswith("/artifacts/"):
            return self._send_artifact(unquote(path[len("/artifacts/"):]), head)
        raise _HttpError(404, "Not found")

    def _send_file(self, fpath: Path, ctype: str, root: Path, head: bool, cache: str = "no-store") -> None:
        try:
            if fpath.is_symlink():
                raise _HttpError(404, "Not found")
            resolved = fpath.resolve()
            resolved.relative_to(root)
            if not resolved.is_file() or resolved.stat().st_size > MAX_ARTIFACT_BYTES:
                raise _HttpError(404, "Not found")
            data = resolved.read_bytes()
        except _HttpError:
            raise
        except (ValueError, OSError):
            raise _HttpError(404, "Not found") from None
        self._send(200, ctype, data, cache=cache, head=head)

    def _send_artifact(self, name: str, head: bool) -> None:
        ctype = ARTIFACT_WHITELIST.get(name)
        run_dir = self.server.state.snapshot()["run_dir"]
        if ctype is None or run_dir is None or "/" in name or "\\" in name or ".." in name:
            raise _HttpError(404, "Not found")
        self._send_file(Path(run_dir) / name, ctype, Path(run_dir).resolve(), head, cache="no-cache")

    def _send_chart(self, head: bool) -> None:
        payload = self.server.build_metrics()
        run, epochs = payload["run"], payload["epochs"]
        title = f"{run.get('name') or 'training run'} ({run.get('arch') or 'unknown'})"
        last = epochs[-1] if epochs else {}
        sig = (run.get("id"), title, len(epochs), last.get("epoch"), last.get("train_loss"),
               last.get("val_loss"), last.get("map50"), last.get("map5095"), last.get("f1"))
        try:
            png = self.server.get_chart_png(sig, epochs, title)
        except RuntimeError as exc:
            return self._json(501, {"error": str(exc)}, head)
        self._send(200, _PNG, png, head=head)

    def _handle_post(self, path: str) -> None:
        srv = self.server
        if path not in ("/api/run/select", "/api/target/select", "/api/demo/control"):
            self._drain_body()
            raise _HttpError(404, "Not found")
        body = self._read_json()
        if path == "/api/target/select":
            return self._json(200, srv.select_target(body.get("target_id")))
        if path == "/api/demo/control":
            return self._json(200, srv.control_demo(body))
        return self._json(200, srv.select_run(body))


class MonitorServer(ThreadingHTTPServer):
    """Threaded HTTP server: loopback by default, RFC1918 clients only with allow_lan."""

    allow_reuse_address = True
    daemon_threads = True

    def __init__(
        self, host: str = "127.0.0.1", port: int = 6007, run_dir: Path | str | None = None,
        runs_dir: Path | str | None = None, target_epochs: int | None = 70,
        target_id: str = "esp32-s3-n16r8", demo: bool = False, demo_profile: str = "yolov5n",
        demo_speed: float = 1.0, extra_profiles: list[dict[str, Any]] | None = None,
        allow_lan: bool = False, web_dir: Path | str | None = None,
    ) -> None:
        if not allow_lan and host not in LOOPBACK_NAMES:
            raise ValueError(f"Refusing non-loopback bind {host!r} without allow_lan=True")
        if demo_profile not in DEMO_PROFILES:
            raise ValueError(f"demo_profile must be one of {DEMO_PROFILES}")
        self.allow_lan = bool(allow_lan)
        self.extra_profiles = list(extra_profiles or [])
        if target_id not in self._profile_ids():
            raise ValueError(f"Unknown MCU target {target_id!r}")
        self.web_dir = (Path(web_dir) if web_dir is not None else DEFAULT_WEB_DIR).resolve()
        self.runs_dir = Path(runs_dir).resolve() if runs_dir is not None else None
        pinned = Path(run_dir).resolve() if run_dir is not None else None
        epochs = int(target_epochs) if target_epochs else None
        self.state = _ActiveState(pinned, bool(demo), demo_profile, target_id, epochs, demo_speed=demo_speed)
        if pinned is None and not demo:
            found = self._discovered()
            if found:
                newest = max(found, key=lambda item: item[0].get("mtime") or 0)
                self.state.set_run(newest[1], newest[0].get("run_id"))
        self._est_lock = threading.Lock()
        self._est_cache: tuple[tuple[Any, ...], float, dict[str, Any]] | None = None
        self._cmp_lock = threading.Lock()
        self._cmp_cache: tuple[tuple[Any, ...], float, list[dict[str, Any]]] | None = None
        self._chart_lock = threading.Lock()
        self._chart_cache: tuple[tuple[Any, ...], bytes] | None = None
        self._closed = False
        if ":" in host:
            self.address_family = socket.AF_INET6
        super().__init__((host, port), _Handler)

    def _profile_ids(self) -> list[str]:
        return [str(p.get("id")) for p in mcu_estimator.list_profiles(self.extra_profiles)]

    def _discovered(self) -> list[tuple[dict[str, Any], Path]]:
        """Return (public entry, resolved path) pairs for runs under runs_dir, confined to it."""
        out: list[tuple[dict[str, Any], Path]] = []
        if self.runs_dir is None:
            return out
        for entry in parsers.discover_runs(self.runs_dir):
            raw_path = entry.get("path") or entry.get("run_dir")
            if not raw_path or not RUN_ID_RE.match(str(entry.get("run_id", ""))):
                continue
            resolved = Path(raw_path).resolve()
            if resolved != self.runs_dir and self.runs_dir not in resolved.parents:
                continue
            out.append((entry, resolved))
        return out

    def _all_runs(self) -> list[tuple[dict[str, Any], Path]]:
        runs = self._discovered()
        pinned = self.state.pinned_dir
        if pinned is not None and all(p != pinned for _, p in runs):
            runs.insert(0, ({"run_id": PINNED_RUN_ID, "name": pinned.name, "pinned": True}, pinned))
        return runs

    def _estimate(self, target_id: str, run_dir: Path | None, imgsz: int) -> dict[str, Any]:
        key, now = (target_id, str(run_dir), imgsz), time.monotonic()
        with self._est_lock:
            if self._est_cache and self._est_cache[0] == key and now - self._est_cache[1] < 2.0:
                return self._est_cache[2]
        result = mcu_estimator.estimate_for_target(
            target_id, run_dir=run_dir, imgsz=imgsz, extra_profiles=self.extra_profiles or None
        )
        with self._est_lock:
            self._est_cache = (key, now, result)
        return result

    def _estimate_all(self, run_dir: Path | None, imgsz: int, demo_mode: bool) -> list[dict[str, Any]]:
        key, now = (str(run_dir), imgsz, demo_mode), time.monotonic()
        with self._cmp_lock:
            if self._cmp_cache and self._cmp_cache[0] == key and now - self._cmp_cache[1] < 2.0:
                return self._cmp_cache[2]
        result = mcu_estimator.estimate_all_targets(
            run_dir=run_dir, imgsz=imgsz, extra_profiles=self.extra_profiles or None
        )
        with self._cmp_lock:
            self._cmp_cache = (key, now, result)
        return result

    def get_chart_png(self, sig: tuple[Any, ...], epochs: list[dict[str, Any]], title: str) -> bytes:
        """Cache rendered chart PNGs keyed by the visible epoch signature."""
        with self._chart_lock:
            if self._chart_cache is not None and self._chart_cache[0] == sig:
                return self._chart_cache[1]
        png = _render_chart(epochs, title)
        with self._chart_lock:
            self._chart_cache = (sig, png)
        return png

    def build_metrics(self) -> dict[str, Any]:
        snap = self.state.snapshot()
        run_dir, sim, target_epochs = snap["run_dir"], snap["simulator"], self.state.target_epochs
        if snap["demo_mode"] and sim is not None:
            parsed = {**sim.snapshot(), "name": sim.name}
        elif run_dir is not None:
            parsed = {**parsers.parse_results_csv(run_dir, target_epochs=target_epochs), "name": run_dir.name}
        else:
            parsed = {}
        epochs = list(parsed.get("epochs") or [])
        raw_status = parsed.get("status") if isinstance(parsed.get("status"), dict) else {}
        status = {
            "state": raw_status.get("state", "waiting"), "message": raw_status.get("message", ""),
            "progress_pct": raw_status.get("progress_pct", 0.0), "elapsed_s": raw_status.get("elapsed_s"),
        }
        imgsz = parsed.get("imgsz")
        imgsz_int = imgsz if isinstance(imgsz, int) and imgsz > 0 else 96
        run = {
            "id": snap["run_id"], "name": parsed.get("name") or "",
            "path": run_dir.name if run_dir else None, "arch": parsed.get("arch", "unknown"),
            "imgsz": imgsz, "target_epochs": parsed.get("target_epochs", target_epochs),
            "demo_mode": snap["demo_mode"],
        }
        sys_info = telemetry.query_host_system(workspace_dir=run_dir, runs_dir=self.runs_dir or run_dir)
        gpu = telemetry.query_accelerator()
        history = self.state.history.record(sys_info, gpu)
        os_info = telemetry.detect_os()
        profiles = mcu_estimator.list_profiles(self.extra_profiles)
        profile = next((p for p in profiles if p.get("id") == snap["target_id"]), {})
        eff_dir = None if snap["demo_mode"] else run_dir
        estimate = self._estimate(snap["target_id"], eff_dir, imgsz_int)
        comparison = self._estimate_all(eff_dir, imgsz_int, bool(snap["demo_mode"]))
        mcu_profile = {**(estimate.get("target") or profile), "budget_status": estimate.get("budget_status")}
        return {
            "environment": telemetry.build_environment(os_info, sys_info, gpu, parsed, mcu_profile),
            "run": run, "status": status, "epochs": epochs, "best": parsed.get("best"),
            "latest": parsed.get("latest") or (epochs[-1] if epochs else None),
            "system": sys_info, "gpu": gpu, "telemetry_history": history,
            "mcu_estimate": estimate, "mcu_comparison": comparison, "mcu_profiles": profiles,
            "artifacts": [] if snap["demo_mode"] else list(parsed.get("artifacts") or []),
            "demo_mode": snap["demo_mode"], "demo_speed": float(snap["demo_speed"]),
            "allow_lan": bool(self.allow_lan), "runtimes": telemetry.detect_runtimes(),
        }

    def build_system(self) -> dict[str, Any]:
        run_dir = self.state.snapshot()["run_dir"]
        os_info = telemetry.detect_os()
        sys_info = telemetry.query_host_system(workspace_dir=run_dir, runs_dir=self.runs_dir or run_dir)
        gpu = telemetry.query_accelerator()
        return {
            "os": os_info, "hardware": {"cpu": sys_info.get("cpu"), "ram": sys_info.get("ram")},
            "accelerator": gpu, "runtimes": telemetry.detect_runtimes(),
            "storage": sys_info.get("storage"), "system": sys_info, "gpu": gpu,
        }

    def build_runs(self) -> dict[str, Any]:
        snap = self.state.snapshot()
        return {
            "runs": [_strip_paths(entry) for entry, _ in self._all_runs()],
            "active_run_id": snap["run_id"], "demo_mode": snap["demo_mode"],
            "demo_profiles": list(DEMO_PROFILES),
        }

    def get_compare_run(self, run_id: str) -> dict[str, Any]:
        """Return baseline epoch curves for a demo profile or discovered run_id."""
        if not isinstance(run_id, str) or not run_id or "/" in run_id or "\\" in run_id or ".." in run_id or not RUN_ID_RE.match(run_id):
            raise _HttpError(400, "Invalid run_id")
        if run_id in ("demo-yolov5n", "demo-yolov8n"):
            sim = parsers.DemoRunSimulator(profile=run_id.split("-", 1)[1], target_epochs=self.state.target_epochs)
            sim.jump_to_end()
            parsed = dict(sim.snapshot())
            name, arch = sim.name, parsed.get("arch", sim.arch)
            imgsz = parsed.get("imgsz", sim.imgsz)
        else:
            match = next(((e, p) for e, p in self._all_runs() if e.get("run_id") == run_id), None)
            if match is None:
                raise _HttpError(404, "Unknown run_id")
            entry, rdir = match
            parsed = dict(parsers.parse_results_csv(rdir, target_epochs=self.state.target_epochs))
            name, arch, imgsz = entry.get("name") or rdir.name, parsed.get("arch", "unknown"), parsed.get("imgsz")
        return {"ok": True, "run_id": run_id, "name": name, "arch": arch,
                "imgsz": imgsz, "epochs": list(parsed.get("epochs") or [])}

    def select_target(self, target_id: Any) -> dict[str, Any]:
        if not isinstance(target_id, str) or target_id not in self._profile_ids():
            raise _HttpError(400, "Unknown target_id")
        self.state.set_target(target_id)
        return {"ok": True, "target_id": target_id}

    def control_demo(self, body: dict[str, Any]) -> dict[str, Any]:
        action = body.get("action")
        if not isinstance(action, str):
            raise _HttpError(400, "action must be a string")
        return self.state.control_demo(action, body.get("speed"))

    def select_run(self, body: dict[str, Any]) -> dict[str, Any]:
        """Switch the active run. Only demo profiles or discovered run ids are accepted, never paths."""
        if "demo" in body:
            if not isinstance(body["demo"], bool):
                raise _HttpError(400, "demo must be a boolean")
            if body["demo"]:
                profile = body.get("profile", "yolov5n")
                if profile not in DEMO_PROFILES:
                    raise _HttpError(400, f"profile must be one of {list(DEMO_PROFILES)}")
                self.state.set_demo(profile)
            else:
                runs = self._all_runs()
                entry, path = runs[0] if runs else ({"run_id": None}, None)
                self.state.set_run(path, entry.get("run_id"))
        elif "run_id" in body:
            run_id = body["run_id"]
            if not isinstance(run_id, str) or not RUN_ID_RE.match(run_id):
                raise _HttpError(400, "Invalid run_id")
            match = next(((e, p) for e, p in self._all_runs() if e.get("run_id") == run_id), None)
            if match is None:
                raise _HttpError(404, "Unknown run_id")
            self.state.set_run(match[1], run_id)
        else:
            raise _HttpError(400, "Provide either demo or run_id")
        snap = self.state.snapshot()
        return {"ok": True, "active_run_id": snap["run_id"], "demo_mode": snap["demo_mode"]}

    def handle_error(self, request: Any, client_address: Any) -> None:
        if isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError, ConnectionAbortedError)):
            return
        super().handle_error(request, client_address)

    def close(self) -> None:
        """Release the listening socket once."""
        if self._closed:
            return
        self._closed = True
        self.server_close()
