# Architecture

`mcu-yolo-training-monitor` is a stdlib-first local HTTP dashboard and ONNX helper suite for monitoring low-resolution YOLO training runs and estimating deployment budgets across microcontrollers and edge SBCs.

## System Flow

```mermaid
flowchart LR
  subgraph Inputs["Inputs"]
    CSV["results.csv + status.json\n(YOLOv5 / YOLOv8 / v11)"]
    PROF["onnx_profile.json / ei_profile.json\n(optional run metadata)"]
    DEMO["DemoRunSimulator\n(yolov5n / yolov8n)"]
    HOST["Host OS + CPU/RAM/Disk\n+ CUDA / MPS / ROCm / DirectML"]
  end

  subgraph Core["mcu_yolo_monitor"]
    PAR["parsers.py"]
    EST["mcu_estimator.py"]
    TEL["telemetry.py"]
    SRV["server.py\n(ThreadingHTTPServer)"]
  end

  UI["Zero-CDN Web UI\n(EN/ID, Light/Dark, SVG)"]
  CLI["cli.py\n(doctor, patch-onnx,\nprofile-onnx, make-calib)"]

  CSV --> PAR
  DEMO --> PAR
  PROF --> EST
  HOST --> TEL
  PAR --> SRV
  EST --> SRV
  TEL --> SRV
  SRV -->|"GET /api/*, /artifacts/*"| UI
  UI -->|"POST /api/run/select, /api/target/select"| SRV
  CLI --> SRV
```

## Module Responsibilities

| Module | Responsibility |
|--------|----------------|
| `cli.py` | CLI dispatch for the live server flags (`--demo`, `--demo-speed`, `--run-dir`, `--runs-dir`, `--epochs`, `--target`, `--profile-json`, `--host`, `--port`, `--allow-lan`, `--no-open`) plus subcommands `doctor`, `patch-onnx`, `profile-onnx`, and `make-calib`. |
| `parsers.py` | BOM-safe `results.csv` parser for YOLOv5 and Ultralytics YOLOv8/v11, finite-number sanitization, `status.json`/`opt.yaml`/`args.yaml` metadata loading, opaque `run_id` run discovery (`discover_runs`, `resolve_run_id`), `ARTIFACT_WHITELIST`, and `DemoRunSimulator`. |
| `accelerators.py` | Cross-OS GPU/accelerator probing (`CUDA` via `nvidia-smi`, Apple `MPS`, `ROCm`, `DirectML`, CPU fallback) decoupled from host telemetry collection. |
| `telemetry.py` | Cross-OS host inspection (`detect_os`, `detect_runtimes`, `query_host_system`, `query_accelerator`), thread-safe 120-point `TelemetryHistory` ring buffer, and `build_environment()` builder. Uses `psutil` and `accelerators.py` when present, with stdlib fallbacks. |
| `mcu_estimator.py` | 6 built-in MCU/edge profiles (`esp32-s3-n16r8`, `esp32-cam`, `stm32h7`, `rp2040`, `cortex-m55-u55`, `rpi-zero2w`), custom JSON profile loader (`load_custom_profile`), and `estimate_for_target()` for `int8` and `float32` latency, RAM, Flash, and budget verdict (`PASS`, `WARN`, `EXCEEDS`). |
| `chart_export.py` | Pure-stdlib CSV/Markdown export builders and optional Pillow 2-panel loss and mAP/F1 PNG chart renderer. |
| `server.py` | Loopback-first `ThreadingHTTPServer` serving strictly whitelisted static assets and training artifacts, REST endpoints, CSV/Markdown exports, optional Pillow PNG chart, demo replay controls, and hardened HTTP guards. |
| `web/` | Static `index.html`, `styles.css`, `i18n.js` (bilingual `EN`/`ID` dictionary and per-section `?` explainer copy), `charts.js` (SVG curves, baseline dashed overlay, and telemetry chart renderers), and `app.js` (state, onboarding guide, banners, Compare All MCU Targets matrix, epoch table, and artifact gallery). |
| `tools/onnx_norm01.py` | Optional-dependency ONNX helpers (`[onnx]`/`[charts]`): `patch_yolov5_inhead_norm01`, `profile_onnx`, and `build_calibration_npy`, plus CLI handlers `run_patch_cli`, `run_profile_cli`, and `run_calib_cli`. |

## HTTP API Contract

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/` | Serves `web/index.html`. |
| `GET` | `/static/styles.css`, `/static/i18n.js`, `/static/charts.js`, `/static/app.js` | Serves strictly whitelisted static files with `.resolve()` parent checks. |
| `GET` | `/api/metrics` | Returns `environment`, `run`, `status`, `epochs`, `best`, `latest`, `system`, `gpu`, `telemetry_history`, `mcu_estimate`, `mcu_profiles`, `mcu_comparison`, `artifacts`, `demo_mode`, `demo_speed`, `allow_lan`, and `runtimes`. |
| `GET` | `/api/system` | Live OS, hardware, accelerator, runtime flags, and storage summary. |
| `GET` | `/api/runs` | Returns `{runs, active_run_id, demo_mode}`. Server strips raw filesystem paths before sending to clients. |
| `GET` | `/api/compare?run_id=...` | Returns parsed epoch series and summary metrics for an opaque `run_id` to power the Baseline Run dashed overlay on training curves. |
| `GET` | `/api/export.csv` | Downloads active run epoch metrics as a pure-stdlib CSV file. |
| `GET` | `/api/report.md` | Downloads an active run summary and MCU budget report as a pure-stdlib Markdown file. |
| `POST` | `/api/run/select` | Accepts `{demo: true, profile: "yolov5n" | "yolov8n"}` or `{run_id: "<opaque_id>"}`. Rejects arbitrary filesystem paths. |
| `POST` | `/api/target/select` | Accepts `{target_id: "<profile_id>"}`. Returns `400` for unknown IDs. |
| `POST` | `/api/demo/control` | Controls demo replay (`restart`, `speed` `1`/`3`, `jump_end`) when demo mode is active. |
| `GET` | `/api/chart.png` | 2-panel loss and mAP/F1 PNG chart when Pillow is installed; clean JSON `501` otherwise. |
| `GET` | `/artifacts/<name>` | Serves whitelisted run images (`results.png`, `confusion_matrix.png`, `F1_curve.png`, `PR_curve.png`, etc.) from the active `run_dir` only. |

### `environment` Schema

`GET /api/metrics` always returns a 4-key `environment` object powering the UI Environment Strip:

```json
{
  "os": { "name": "Windows", "release": "11", "version": "...", "machine": "AMD64", "python_version": "3.12.x" },
  "hardware": {
    "cpu_name": "...", "cpu_cores_logical": 16, "cpu_cores_physical": 12, "cpu_freq_mhz": 2600,
    "ram_total_gb": 16.0, "ram_available_gb": 8.4,
    "accelerators": ["CUDA"], "accelerator": "CUDA", "gpu_name": "...", "gpu_temp_c": 52,
    "vram_used_mb": 1200, "vram_total_mb": 8192
  },
  "device": {
    "id": "esp32-s3-n16r8", "name": "ESP32-S3 N16R8", "family": "Xtensa LX7",
    "clock_mhz": 240, "sram_kb": 328.5, "psram_kb": 8192,
    "ram_budget_kb": 4096, "rom_budget_kb": 4096, "budget_status": "PASS"
  },
  "model": {
    "name": "yolov5n_demo_96", "arch": "yolov5", "imgsz": 96,
    "epochs_done": 12, "target_epochs": 70, "state": "running", "demo_mode": true
  }
}
```

## Multi-MCU Estimator Model

`estimate_for_target()` picks the highest-priority data source available for the active run:

1. **`ei_profile` (`ei_profile.json`):** Measured latency, peak RAM, and Flash values (accepted only when `target_id` / `custom_device_name` matches the selected target, or is omitted).
2. **`onnx_profile` (`onnx_profile.json`):** Static graph cost from `profile-onnx` (`img_size`, `total_params`, `conv_macs`, `peak_pair_act_elems`, `onnx_bytes`, `int8_weights_kb`, `fp32_weights_kb`).
3. **`analytical` (baseline scaling):** Scales a YOLOv5n v6.2 `96x96` reference (`1,763,224` params, `46,540,800` conv MACs, `110,592` peak activation elements) quadratically with `(imgsz / 96)^2`.

For each variant (`int8` and `float32`), the estimator computes:

- `nn_latency_ms = conv_macs / macs_per_ms_{int8|fp32}`
- `dsp_latency_ms = dsp_ms_base * (imgsz / 96)^2`
- `peak_ram_kb` and `flash_kb` against `ram_budget_kb` and `rom_budget_kb`
- `budget_status`: `PASS` (`<= 80%`), `WARN` (`80% < pct <= 100%`), or `EXCEEDS` (`> 100%`).

Built-in throughput values are planning baselines, not vendor benchmarks. Supply `--profile-json` or a measured `ei_profile.json` for hardware-specific accuracy.

## ONNX In-Head `norm01` Rationale

Edge Impulse BYOM converts uploaded ONNX models to TFLite `int8`. TFLite quantization requires every input and output of a `Concat` node to share one scale factor. In a standard YOLOv5 `Detect` head, `Concat` merges pixel coordinates (`0..imgsz`) with objectness and class probabilities (`0..1`). The shared quantization scale expands to roughly `imgsz / 255`, collapsing probabilities toward zero.

`patch_yolov5_inhead_norm01()` fixes this inside each detected head (`P3`, `P4`, `P5`, or any subset matching `Concat(Mul<-Add, Mul<-Pow, Split|Slice)`):

1. Scales the stride constant (feeding the `xy` `Mul`) and `anchor_grid` constant (feeding the `wh` `Mul`) by `1 / imgsz`.
2. Inserts `Clip(0, 1)` on both the `xy` and `wh` branches strictly **before** the head `Concat`.
3. Optionally runs `onnxruntime` comparison against the original model and checks that every head `Concat` output stays inside `[0, 1]`.

## Security Boundaries

- **Loopback default:** Binds to `127.0.0.1` unless `--allow-lan` is passed. With `--allow-lan`, client IPs are still restricted to RFC1918 private and loopback ranges.
- **Request validation:** `Host` header check (DNS rebinding guard), `Origin` check (CSRF guard), strict `Content-Type: application/json` on `POST`, and `16 KB` body limit with bounded drain on `413`.
- **Response headers:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, strict self-only `Content-Security-Policy`, and `Cache-Control: no-store` on API and HTML responses.
- **Path safety:** Static assets use `STATIC_WHITELIST` and run artifacts use `ARTIFACT_WHITELIST`, both checked with `.resolve()` parent verification. `POST /api/run/select` resolves opaque `run_id` values server-side inside `runs_dir`.
- **Subprocess & file hygiene:** `nvidia-smi` is invoked without `shell=True` and with a timeout. Calibration image scanning skips symlinks and files over `64 MB`.
- **DOM safety:** Zero CDN dependencies and strict `textContent` / DOM node construction prevent external tracking and XSS from run names or metadata.
