# mcu-yolo-training-monitor

Cross-OS live YOLO training monitor with a multi-MCU latency, RAM, and Flash budget estimator and ONNX quantization helpers.
Runs on Python stdlib alone with a zero-CDN bilingual (`EN` / `ID`) web dashboard, Light/Dark themes, and optional telemetry, chart, and ONNX extras.

## Preview

![MCU YOLO Training Monitor Light Mode](docs/assets/preview_light.png)

![MCU YOLO Training Monitor Dark Mode](docs/assets/preview_dark.png)

## Features

- **Pure-stdlib core:** Starts immediately with zero required third-party packages on Python `>=3.10`.
- **Dual YOLO log parsing:** Reads both YOLOv5 (`metrics/mAP_0.5`, `train/obj_loss`) and Ultralytics YOLOv8/v11 (`metrics/mAP50(B)`, `train/dfl_loss`) `results.csv` files, plus `status.json` metadata.
- **4-column Environment Strip:** Auto-detects **Model**, **Device** (selected MCU target), **OS**, and **Hardware** (CPU, RAM, storage, and CUDA / MPS / ROCm / DirectML / CPU accelerator).
- **Multi-MCU budget estimator:** Compares `int8` and `float32` latency (`NN + DSP`), peak RAM, and Flash against 6 built-in targets or custom JSON profiles (`ei_profile.json` > `onnx_profile.json` > analytical baseline).
- **Interactive zero-CDN Web UI:** Collapsible sections, First-Run Onboarding Guide (`? Guide`), per-section `?` EN/ID explainers, contextual Demo/LAN/analytical warning banners, interactive SVG loss/metric charts with persistent tooltips, Baseline Run dashed overlay on training curves, 120-point host telemetry drawer, sortable epoch table, artifact gallery, `EN | ID` toggle, and WCAG 2.2 AA Light/Dark modes.
- **Compare All MCU Targets matrix:** Evaluates `int8` latency, peak RAM, Flash, and budget verdict across all built-in and custom MCU targets side by side.
- **Pure-stdlib exports:** Download epoch metrics as CSV (`/api/export.csv`) and summary reports as Markdown (`/api/report.md`) with zero third-party dependencies.
- **Demo mode & replay controls:** Built-in `yolov5n` (`96x96`) and `yolov8n` (`160x160`) simulators with `Restart`, `1x`/`3x` speed toggle, `Jump to End`, and `--demo-speed` CLI flag for exploring the dashboard without a GPU or dataset.
- **ONNX helper CLI:** In-head `norm01` patching with `Clip(0, 1)` before `Concat` (prevents Edge Impulse BYOM int8 probability collapse), static model profiling, and deterministic calibration `.npy` generation.
- **Low-resolution hyperparameters:** Includes `configs/hyp_lowres.yaml` tuned for `96x96` to `160x160` YOLOv5 training.

## Support Matrix

| Dimension | Supported |
|-----------|-----------|
| **OS** | Windows, Linux, macOS |
| **Accelerators** | CUDA (`nvidia-smi`), Apple MPS, ROCm, DirectML, CPU fallback |
| **Training Logs** | YOLOv5, Ultralytics YOLOv8/v11, built-in Demo (`yolov5n`, `yolov8n`) |
| **MCU Targets** | ESP32-S3 N16R8, ESP32-CAM, STM32H7, RP2040, Cortex-M55 + Ethos-U55, RPi Zero 2 W, Custom JSON |

## Quickstart

### Install

Core (dashboard, parsers, MCU estimator, demo mode, `doctor`):

```bash
pip install -e .
```

Optional extras (`psutil` telemetry, `pillow` PNG chart export, `numpy` + `onnx` + `onnxruntime` tools):

```bash
pip install -e ".[full]"
```

Individual extras are also available: `.[telemetry]`, `.[charts]`, `.[onnx]`, and `.[dev]`.

### Run

Zero-install demo launcher:

```bash
python run.py --demo
```

Installed CLI commands:

```bash
# Start interactive demo dashboard (default: http://127.0.0.1:6007/)
mcu-train-monitor --demo --demo-speed 1

# Inspect OS, CPU, RAM, storage, accelerators, runtimes, and MCU targets
mcu-train-monitor doctor

# Monitor a real training run directory and target STM32H7
mcu-train-monitor --run-dir runs/exp01 --target stm32h7

# Monitor multiple runs under a root directory with a custom MCU profile
mcu-train-monitor --runs-dir runs --profile-json configs/custom_mcu_example.json --port 6007

# Patch a YOLOv5 ONNX model for Edge Impulse BYOM int8 (xywh 0..1 + Clip before Concat)
mcu-train-monitor patch-onnx --input model.onnx --output model_norm01.onnx --imgsz 96

# Profile an ONNX model into onnx_profile.json for the MCU estimator
mcu-train-monitor profile-onnx --input model.onnx --output-json runs/exp01/onnx_profile.json

# Build a float32 NCHW [0, 1] calibration array from images
mcu-train-monitor make-calib --images dataset/images/val --output calib_96.npy --imgsz 96 --max-samples 200
```

Short alias `mtm` works identically to `mcu-train-monitor`.

## Low-Resolution Training Preset

`configs/hyp_lowres.yaml` reduces `mosaic` (`0.2`), `scale` (`0.15`), and `translate` (`0.05`) and disables rotation/shear/perspective so small objects remain visible at `96x96` to `160x160`:

```bash
python train.py --hyp configs/hyp_lowres.yaml --img 96
```

## Architecture

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the data-flow diagram, HTTP API contract, `environment` schema, estimator formulas, and ONNX in-head `norm01` rationale.

## Testing

Run the unit tests and JS syntax check (no GPU or physical MCU required):

```bash
python -m unittest discover -s tests -v
node --check src/mcu_yolo_monitor/web/i18n.js
node --check src/mcu_yolo_monitor/web/charts.js
node --check src/mcu_yolo_monitor/web/app.js
```

ONNX tool tests skip cleanly when optional `[onnx]` or `[charts]` packages are absent, and run full synthetic graph patch, profiling, and calibration checks when installed.

## Security

- **Loopback default:** Binds to `127.0.0.1` only unless `--allow-lan` is explicitly passed.
- **LAN guard:** With `--allow-lan`, request client IPs are restricted to RFC1918 private and loopback ranges.
- **HTTP hardening:** Enforces `Host` validation (DNS rebinding guard), `Origin` check (CSRF guard), `Content-Type: application/json` on `POST`, `16 KB` body limit, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, and self-only `Content-Security-Policy`.
- **Artifact and static whitelist:** Serves only allowlisted filenames with `.resolve()` parent checks to block path traversal; run switching uses opaque server-side `run_id` values.
- **Repository hygiene:** No credentials, `.env` files, datasets, model weights, or generated outputs are committed (`.gitignore` excludes `runs/`, `outputs/`, `*.pt`, `*.onnx`, `*.tflite`, `*.npy`, `*.csv`).

## License

MIT License. See [`LICENSE`](LICENSE).
