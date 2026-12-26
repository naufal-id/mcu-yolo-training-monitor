"""Training log parsers: YOLOv5 and Ultralytics YOLOv8/v11 `results.csv`, run discovery, demo replay."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import time
from pathlib import Path
from typing import Any, Callable

ARTIFACT_WHITELIST: dict[str, str] = {
    "results.png": "image/png",
    "confusion_matrix.png": "image/png",
    "confusion_matrix_normalized.png": "image/png",
    "F1_curve.png": "image/png",
    "BoxF1_curve.png": "image/png",
    "PR_curve.png": "image/png",
    "BoxPR_curve.png": "image/png",
    "P_curve.png": "image/png",
    "BoxP_curve.png": "image/png",
    "R_curve.png": "image/png",
    "BoxR_curve.png": "image/png",
    "labels.jpg": "image/jpeg",
    "val_batch0_pred.jpg": "image/jpeg",
    "val_batch1_pred.jpg": "image/jpeg",
    "val_batch0_labels.jpg": "image/jpeg",
}

DEFAULT_TARGET_EPOCHS = 70
STALE_AFTER_S = 900.0
MAX_CSV_BYTES = 32 * 1024 * 1024
MAX_RUNS = 200
MAX_SCAN_DEPTH = 3
_SKIP_DIRS = {"weights", "__pycache__", ".git", "node_modules", ".venv", "venv"}

# Each value is a tuple of accepted CSV column names (YOLOv5 first, then YOLOv8/v11).
_COLS: dict[str, tuple[str, ...]] = {
    "epoch": ("epoch",),
    "train_box": ("train/box_loss",),
    "train_obj": ("train/obj_loss",),
    "train_cls": ("train/cls_loss",),
    "train_dfl": ("train/dfl_loss",),
    "val_box": ("val/box_loss",),
    "val_obj": ("val/obj_loss",),
    "val_cls": ("val/cls_loss",),
    "val_dfl": ("val/dfl_loss",),
    "precision": ("metrics/precision", "metrics/precision(B)"),
    "recall": ("metrics/recall", "metrics/recall(B)"),
    "map50": ("metrics/mAP_0.5", "metrics/mAP50(B)", "metrics/mAP50"),
    "map5095": ("metrics/mAP_0.5:0.95", "metrics/mAP50-95(B)", "metrics/mAP50-95"),
    "lr0": ("x/lr0", "lr/pg0"),
}
_REQUIRED = ("epoch", "train_box", "train_cls", "val_box", "val_cls", "precision", "recall", "map50", "map5095")
_CLAMP01 = ("precision", "recall", "map50", "map5095")


def _finite(value: Any) -> float | None:
    """Parse a finite float, rejecting blanks, bools, NaN and inf."""
    if value is None or isinstance(value, bool):
        return None
    try:
        out = float(str(value).strip())
    except ValueError:
        return None
    return out if math.isfinite(out) else None


def _pos_int(value: Any) -> int | None:
    num = _finite(value)
    return int(num) if num is not None and num >= 1 else None


def _read_json(path: Path) -> dict[str, Any]:
    try:
        if not path.is_file() or path.stat().st_size > 1024 * 1024:
            return {}
        obj = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return obj if isinstance(obj, dict) else {}


def _yaml_int(run: Path, keys: tuple[str, ...]) -> int | None:
    """Read a scalar int from opt.yaml (YOLOv5) or args.yaml (Ultralytics) without a YAML dependency."""
    for fname in ("opt.yaml", "args.yaml"):
        path = run / fname
        try:
            if not path.is_file() or path.stat().st_size > 256 * 1024:
                continue
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                key, sep, rest = line.partition(":")
                if sep and key.strip() in keys:
                    match = re.search(r"\d+", rest)
                    if match and int(match.group()) > 0:
                        return int(match.group())
        except OSError:
            continue
    return None


def _detect_arch(header: list[str]) -> str:
    names = set(header)
    if any(n.endswith("(B)") for n in names) or "train/dfl_loss" in names:
        return "yolov8_v11"
    if "train/obj_loss" in names or "metrics/mAP_0.5" in names:
        return "yolov5"
    return "unknown"


def _lookup(clean: dict[str, str], logical: str) -> float | None:
    for col in _COLS[logical]:
        val = _finite(clean.get(col))
        if val is not None:
            return val
    return None


def _parse_row(clean: dict[str, str], zero_based: bool) -> dict[str, Any] | None:
    vals = {key: _lookup(clean, key) for key in _COLS}
    if any(vals[k] is None for k in _REQUIRED):
        return None
    for key in _CLAMP01:
        vals[key] = max(0.0, min(1.0, vals[key]))  # type: ignore[type-var,arg-type]
    loss = {k: max(0.0, vals[k] or 0.0) for k in _COLS if k.startswith(("train_", "val_"))}
    prec, rec = vals["precision"], vals["recall"]
    f1 = 2.0 * prec * rec / (prec + rec) if prec + rec > 0 else 0.0  # type: ignore[operator]
    raw_epoch = int(round(vals["epoch"]))  # type: ignore[arg-type]
    row: dict[str, Any] = {"epoch": raw_epoch + 1 if zero_based else raw_epoch}
    row.update(loss)
    row["train_loss"] = loss["train_box"] + loss["train_obj"] + loss["train_cls"] + loss["train_dfl"]
    row["val_loss"] = loss["val_box"] + loss["val_obj"] + loss["val_cls"] + loss["val_dfl"]
    row.update(
        precision=prec, recall=rec, f1=f1, map50=vals["map50"], map5095=vals["map5095"],
        fitness=0.1 * vals["map50"] + 0.9 * vals["map5095"],  # type: ignore[operator]
        lr0=vals["lr0"],
    )
    return row


def _read_rows(csv_path: Path) -> tuple[list[dict[str, Any]], str]:
    """Return (rows sorted by epoch, arch). Corrupt rows are skipped, never raised."""
    try:
        if csv_path.stat().st_size > MAX_CSV_BYTES:
            return [], "unknown"
        with open(csv_path, newline="", encoding="utf-8-sig", errors="replace") as fh:
            reader = csv.reader(fh)
            header = [h.strip() for h in next(reader, [])]
            arch = _detect_arch(header)
            parsed: list[dict[str, str]] = [
                {header[i]: cell.strip() for i, cell in enumerate(cells[: len(header)])} for cells in reader if cells
            ]
    except (OSError, csv.Error, StopIteration):
        return [], "unknown"
    epochs = [_finite(p.get("epoch")) for p in parsed]
    zero_based = arch == "yolov5" and any(e == 0 for e in epochs)
    by_epoch: dict[int, dict[str, Any]] = {}
    for clean in parsed:
        row = _parse_row(clean, zero_based)
        if row is not None:
            by_epoch[row["epoch"]] = row
    return [by_epoch[k] for k in sorted(by_epoch)], arch


def _artifacts(run: Path) -> tuple[list[str], str]:
    names: list[str] = []
    sig: list[str] = []
    for name in sorted(ARTIFACT_WHITELIST):
        path = run / name
        try:
            if path.is_file() and not path.is_symlink():
                names.append(name)
                sig.append(f"{name}:{int(path.stat().st_mtime)}")
        except OSError:
            continue
    return names, "|".join(sig)


def _best(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    return max(rows, key=lambda r: (r["fitness"], r["epoch"])) if rows else None


def _payload(
    state: str, message: str, rows: list[dict[str, Any]], target: int, *, arch: str, imgsz: int | None,
    run_dir: str, elapsed_s: float | None, artifacts: list[str], sig: str, demo: bool = False,
    started_at: str | None = None, updated_at: str | None = None,
) -> dict[str, Any]:
    pct = 100.0 if state == "completed" else round(min(100.0, len(rows) / max(1, target) * 100.0), 1)
    status = {"state": state, "message": message, "progress_pct": pct, "elapsed_s": elapsed_s}
    return {
        "state": state, "message": message, "progress_pct": pct, "elapsed_s": elapsed_s, "status": status,
        "run_dir": run_dir, "arch": arch, "imgsz": imgsz, "target_epochs": target,
        "epochs_done": len(rows), "epochs": rows, "best": _best(rows),
        "latest": rows[-1] if rows else None, "artifacts": artifacts, "artifacts_sig": sig,
        "demo_mode": demo, "started_at": started_at, "updated_at": updated_at,
    }


def parse_results_csv(run_dir: str | Path, target_epochs: int | None = None) -> dict[str, Any]:
    """Parse one training run directory into the monitor payload.

    Target epochs priority: status.json, opt.yaml/args.yaml, `target_epochs`, 70.
    """
    run = Path(run_dir)
    status = _read_json(run / "status.json")
    csv_path = run / "results.csv"
    rows, arch = _read_rows(csv_path) if csv_path.is_file() else ([], "unknown")
    target = (
        _pos_int(status.get("target_epochs")) or _yaml_int(run, ("epochs",))
        or _pos_int(target_epochs) or DEFAULT_TARGET_EPOCHS
    )
    imgsz = _pos_int(status.get("img_size")) or _pos_int(status.get("imgsz")) or _yaml_int(run, ("imgsz", "img_size"))
    art, sig = _artifacts(run)
    phase = str(status.get("phase") or "").strip().lower()
    note = str(status.get("message") or "").strip()[:300]

    try:
        age = time.time() - csv_path.stat().st_mtime
    except OSError:
        age = 0.0
    highest_epoch = rows[-1]["epoch"] if rows else 0
    if phase in ("error", "failed", "fail"):
        state, msg = "failed", note or "Training reported an error."
    elif phase in ("completed", "complete", "done", "finished") or (rows and highest_epoch >= target and not phase):
        state, msg = "completed", note or f"Training completed after {len(rows)} epochs."
    elif rows and not phase and age > STALE_AFTER_S:
        state = "failed"
        msg = f"No new epoch for {int(STALE_AFTER_S // 60)} min at epoch {highest_epoch} of {target} (stopped early or interrupted)."
    elif rows or phase in ("running", "training", "starting"):
        state, msg = "running", note or f"Training epoch {highest_epoch} of {target}."
    else:
        state, msg = "waiting", note or "Waiting for the first epoch in results.csv."
    elapsed = _finite(status.get("elapsed_s"))
    return _payload(
        state, msg, rows, target, arch=arch, imgsz=imgsz, run_dir=str(run), elapsed_s=elapsed,
        artifacts=art, sig=sig, started_at=status.get("started_at"), updated_at=status.get("updated_at"),
    )


def _run_id(rel: str) -> str:
    return hashlib.sha1(rel.encode("utf-8")).hexdigest()[:12]


def _walk_runs(root: Path) -> list[Path]:
    found: list[Path] = []
    stack: list[tuple[Path, int]] = [(root, 0)]
    while stack and len(found) < MAX_RUNS:
        cur, depth = stack.pop()
        try:
            if (cur / "results.csv").is_file() or (cur / "status.json").is_file():
                found.append(cur)
                continue
            if depth >= MAX_SCAN_DEPTH:
                continue
            for child in sorted(cur.iterdir()):
                if child.is_dir() and not child.is_symlink() and child.name not in _SKIP_DIRS:
                    stack.append((child, depth + 1))
        except OSError:
            continue
    return found


def discover_runs(runs_dir: str | Path | None) -> list[dict[str, Any]]:
    """List runs under `runs_dir` (newest first). `path` is for server-side use only."""
    if not runs_dir:
        return []
    root = Path(runs_dir)
    try:
        root_res = root.resolve()
        if not root_res.is_dir():
            return []
    except OSError:
        return []
    out: list[dict[str, Any]] = []
    for path in _walk_runs(root_res):
        rel = path.relative_to(root_res).as_posix() or path.name
        info = parse_results_csv(path)
        try:
            mtime = max(p.stat().st_mtime for p in (path / "results.csv", path / "status.json", path) if p.exists())
        except (OSError, ValueError):
            mtime = 0.0
        out.append({
            "run_id": _run_id(rel), "name": path.name if rel == path.name else rel, "path": str(path), "rel": rel,
            "arch": info["arch"], "state": info["state"], "epochs_done": info["epochs_done"],
            "target_epochs": info["target_epochs"], "imgsz": info["imgsz"], "mtime": mtime,
        })
    out.sort(key=lambda r: r["mtime"], reverse=True)
    return out


def resolve_run_id(runs_dir: str | Path | None, run_id: str) -> Path | None:
    """Map an opaque run id back to a directory by re-scanning `runs_dir` (never trusts client paths)."""
    if not isinstance(run_id, str) or not re.fullmatch(r"[0-9a-f]{12}", run_id):
        return None
    for run in discover_runs(runs_dir):
        if run["run_id"] == run_id:
            return Path(run["path"])
    return None


# Demo curves: (name, arch, imgsz, epochs, loss start/end for box, obj-or-dfl, cls, map50 end, map5095 end, P end, R end)
_DEMO_PROFILES: dict[str, dict[str, Any]] = {
    "yolov5n": {
        "name": "yolov5n_demo_96", "arch": "yolov5", "imgsz": 96, "epochs": 70,
        "box": (0.130, 0.045), "obj": (0.045, 0.020), "cls": (0.040, 0.012), "dfl": (0.0, 0.0),
        "map50": 0.62, "map5095": 0.31, "p": 0.66, "r": 0.58, "lr": 0.01,
    },
    "yolov8n": {
        "name": "yolov8n_demo_160", "arch": "yolov8_v11", "imgsz": 160, "epochs": 50,
        "box": (1.60, 0.78), "obj": (0.0, 0.0), "cls": (2.20, 0.62), "dfl": (1.50, 1.02),
        "map50": 0.71, "map5095": 0.45, "p": 0.74, "r": 0.66, "lr": 0.01,
    },
}


class DemoRunSimulator:
    """Synthetic training replay that advances with wall time (no GPU or dataset needed)."""

    def __init__(
        self, profile: str = "yolov5n", target_epochs: int | None = None, seconds_per_epoch: float = 2.0,
        clock: Callable[[], float] = time.monotonic, speed_multiplier: float = 1.0,
    ) -> None:
        key = str(profile).lower()
        if key not in _DEMO_PROFILES:
            raise ValueError(f"unknown demo profile {profile!r}; use one of {sorted(_DEMO_PROFILES)}")
        self.profile = key
        self._cfg = _DEMO_PROFILES[key]
        self.name: str = self._cfg["name"]
        self.arch: str = self._cfg["arch"]
        self.imgsz: int = self._cfg["imgsz"]
        self.target_epochs = _pos_int(target_epochs) or self._cfg["epochs"]
        self.seconds_per_epoch = max(0.05, float(seconds_per_epoch))
        self.speed_multiplier = max(0.25, min(20.0, float(speed_multiplier)))
        self._clock = clock
        self._base_elapsed = 0.0
        self._seg_t0 = clock()
        self._t0 = self._seg_t0
        self._cache: dict[int, dict[str, Any]] = {}

    def _sim_elapsed(self) -> float:
        return self._base_elapsed + max(0.0, self._clock() - self._seg_t0) * self.speed_multiplier

    def set_speed(self, multiplier: float) -> float:
        """Update playback speed multiplier (0.25x..20.0x) without jumping elapsed progress."""
        new_speed = max(0.25, min(20.0, float(multiplier)))
        now = self._clock()
        self._base_elapsed = self._base_elapsed + max(0.0, now - self._seg_t0) * self.speed_multiplier
        self._seg_t0 = now
        self.speed_multiplier = new_speed
        return new_speed

    def jump_to_end(self) -> None:
        """Advance synthetic replay immediately to the final epoch."""
        self._base_elapsed = self.target_epochs * self.seconds_per_epoch
        self._seg_t0 = self._clock()

    def restart(self) -> None:
        """Replay from the first epoch while preserving speed_multiplier."""
        self._base_elapsed = 0.0
        self._seg_t0 = self._clock()
        self._t0 = self._seg_t0

    def _epoch_row(self, epoch: int) -> dict[str, Any]:
        cached = self._cache.get(epoch)
        if cached is not None:
            return cached
        cfg, n = self._cfg, self.target_epochs
        frac = epoch / n
        decay = math.exp(-4.0 * frac)
        rise = 1.0 - math.exp(-5.0 * frac)
        wob = 1.0 + 0.04 * math.sin(epoch * 1.7) + 0.02 * math.cos(epoch * 0.9)

        def loss(key: str, gap: float = 1.0) -> float:
            start, end = cfg[key]
            return (end + (start - end) * decay) * wob * gap

        vals = {
            "train_box": loss("box"), "train_obj": loss("obj"), "train_cls": loss("cls"), "train_dfl": loss("dfl"),
            "val_box": loss("box", 1.0 + 0.10 * frac), "val_obj": loss("obj", 1.0 + 0.10 * frac),
            "val_cls": loss("cls", 1.0 + 0.12 * frac), "val_dfl": loss("dfl", 1.0 + 0.08 * frac),
        }
        prec = cfg["p"] * rise * (1.0 + 0.03 * math.sin(epoch * 2.3))
        rec = cfg["r"] * rise * (1.0 + 0.03 * math.cos(epoch * 1.9))
        m50 = cfg["map50"] * rise * (1.0 + 0.02 * math.sin(epoch * 1.3))
        m95 = cfg["map5095"] * rise * (1.0 + 0.02 * math.cos(epoch * 1.1))
        prec, rec, m50, m95 = (max(0.0, min(1.0, v)) for v in (prec, rec, m50, m95))
        f1 = 2.0 * prec * rec / (prec + rec) if prec + rec > 0 else 0.0
        row: dict[str, Any] = {"epoch": epoch, **vals}
        row["train_loss"] = vals["train_box"] + vals["train_obj"] + vals["train_cls"] + vals["train_dfl"]
        row["val_loss"] = vals["val_box"] + vals["val_obj"] + vals["val_cls"] + vals["val_dfl"]
        row.update(
            precision=prec, recall=rec, f1=f1, map50=m50, map5095=m95, fitness=0.1 * m50 + 0.9 * m95,
            lr0=cfg["lr"] * (1.0 - 0.9 * frac),
        )
        self._cache[epoch] = row
        return row

    def snapshot(self) -> dict[str, Any]:
        """Return the run payload for the current moment (same shape as `parse_results_csv`)."""
        elapsed = self._sim_elapsed()
        done = min(self.target_epochs, 1 + int(elapsed / self.seconds_per_epoch))
        rows = [self._epoch_row(e) for e in range(1, done + 1)]
        finished = done >= self.target_epochs
        state = "completed" if finished else "running"
        msg = (
            f"Demo replay finished ({done} epochs, synthetic data)." if finished
            else f"Demo replay: epoch {done} of {self.target_epochs} (synthetic data)."
        )
        return _payload(
            state, msg, rows, self.target_epochs, arch=self.arch, imgsz=self.imgsz, run_dir=f"demo:{self.name}",
            elapsed_s=round(elapsed, 1), artifacts=[], sig="", demo=True,
        )
