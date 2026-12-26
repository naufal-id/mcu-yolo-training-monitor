"""Unit tests for core modules: telemetry, mcu_estimator, parsers, cli."""
from __future__ import annotations

import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from mcu_yolo_monitor import __version__, accelerators, cli, mcu_estimator, parsers, telemetry


YOLOV5_CSV = (
    "\ufeff               epoch,      train/box_loss,      train/obj_loss,      train/cls_loss,"
    "   metrics/precision,      metrics/recall,     metrics/mAP_0.5,metrics/mAP_0.5:0.95,"
    "        val/box_loss,        val/obj_loss,        val/cls_loss,               x/lr0\n"
    "                   0,             0.120,               0.040,               0.030,"
    "             0.200,               0.150,               0.100,               0.040,"
    "             0.130,               0.042,               0.032,               0.010\n"
    "                   1,             0.090,               0.030,               0.020,"
    "             0.500,               0.450,               0.400,               0.200,"
    "             0.100,               0.032,               0.022,               0.008\n"
)

YOLOV8_CSV = (
    "epoch,time,train/box_loss,train/cls_loss,train/dfl_loss,"
    "metrics/precision(B),metrics/recall(B),metrics/mAP50(B),metrics/mAP50-95(B),"
    "val/box_loss,val/cls_loss,val/dfl_loss,lr/pg0\n"
    "1,5.2,1.50,2.10,1.40,0.40,0.35,0.30,0.15,1.60,2.20,1.45,0.01\n"
    "2,10.1,1.20,1.60,1.25,0.65,0.60,0.58,0.32,1.30,1.70,1.30,0.009\n"
)


class TestTelemetry(unittest.TestCase):
    def test_version_is_v1_1_0(self) -> None:
        self.assertEqual(__version__, "1.1.0")

    def test_accelerators_module_and_telemetry_mock_compat(self) -> None:
        self.assertIn("cuda", accelerators._BACKEND_LABELS)
        self.assertEqual(accelerators._parse_float_field("42.5"), 42.5)
        self.assertIsNone(accelerators._parse_float_field("[N/A]"))
        self.assertIs(telemetry._parse_float_field, accelerators._parse_float_field)
        self.assertIs(telemetry._probe_nvidia_smi, accelerators._probe_nvidia_smi)
        self.assertIs(telemetry._probe_mps_hint, accelerators._probe_mps_hint)
        self.assertIs(telemetry._probe_rocm_or_directml, accelerators._probe_rocm_or_directml)

        fake_cuda = {
            "available": True, "backend": "cuda", "name": "Mock GPU",
            "util_pct": 50.0, "temp_c": 60.0, "vram_used_mb": 2048.0, "vram_total_mb": 8192.0,
            "power_w": 75.0, "accelerators": ["CUDA"], "devices": [{"backend": "cuda", "name": "Mock GPU"}],
        }
        with mock.patch.object(telemetry, "_probe_nvidia_smi", return_value=fake_cuda):
            gpu = telemetry.query_accelerator(ttl_s=0.0)
        self.assertTrue(gpu["available"])
        self.assertEqual(gpu["backend"], "cuda")
        self.assertEqual(gpu["name"], "Mock GPU")

    def test_detect_os_and_runtimes(self) -> None:
        info = telemetry.detect_os()
        for key in ("name", "release", "version", "machine", "python_version"):
            self.assertIn(key, info)
        self.assertIn(info["name"], ("Windows", "Linux", "macOS", "Unknown"))

        rt = telemetry.detect_runtimes()
        for key in ("psutil", "pillow", "numpy", "onnx", "onnxruntime", "torch"):
            self.assertIn(key, rt)
            self.assertIsInstance(rt[key], bool)

    def test_query_host_system_and_history(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            runs = Path(td) / "runs"
            outs = Path(td) / "outputs"
            runs.mkdir()
            outs.mkdir()
            (runs / "a.bin").write_bytes(b"x" * 1024)
            sys_info = telemetry.query_host_system(workspace_dir=td, runs_dir=runs, outputs_dir=outs, ttl_s=0.0)
            for key in ("available", "cpu", "ram", "storage", "workspace_mb", "runs_mb", "outputs_mb"):
                self.assertIn(key, sys_info)
            self.assertTrue(sys_info["storage"]["available"])

            hist = telemetry.TelemetryHistory(maxlen=3)
            gpu = {"available": False, "backend": "cpu", "name": "CPU", "accelerators": ["CPU"]}
            for _ in range(5):
                samples = hist.record(sys_info, gpu, min_interval_s=0.0)
            self.assertEqual(len(samples), 3)
            self.assertEqual(len(hist.snapshot()), 3)

    def test_query_accelerator_cpu_fallback(self) -> None:
        with mock.patch.object(telemetry, "_probe_nvidia_smi", return_value=None), \
             mock.patch.object(telemetry, "_probe_mps_hint", return_value=None), \
             mock.patch.object(telemetry, "_probe_rocm_or_directml", return_value=None):
            gpu = telemetry.query_accelerator(ttl_s=0.0)
        self.assertFalse(gpu["available"])
        self.assertEqual(gpu["backend"], "cpu")
        self.assertEqual(gpu["accelerators"], ["CPU"])

    def test_build_environment_contract(self) -> None:
        os_info = telemetry.detect_os()
        sys_info = {
            "cpu": {"name": "TestCPU", "cores_logical": 8, "cores_physical": 4, "freq_mhz": 3200.0},
            "ram": {"total_gb": 16.0, "avail_gb": 8.0},
        }
        gpu_info = {"available": True, "backend": "cuda", "name": "TestGPU", "temp_c": 55.0, "vram_used_mb": 1000.0, "vram_total_mb": 8000.0, "accelerators": ["CUDA"]}
        run_info = {"name": "demo_run", "arch": "yolov5", "imgsz": 96, "epochs_done": 5, "target_epochs": 10, "state": "running", "demo_mode": True}
        mcu_prof = {"id": "esp32-s3-n16r8", "name": "ESP32-S3 N16R8", "family": "Xtensa LX7", "clock_mhz": 240, "sram_kb": 328.5, "psram_kb": 8192, "ram_budget_kb": 4096, "rom_budget_kb": 4096, "budget_status": "PASS"}
        env = telemetry.build_environment(os_info, sys_info, gpu_info, run_info, mcu_prof)
        self.assertEqual(set(env.keys()), {"os", "hardware", "device", "model"})
        self.assertEqual(env["hardware"]["accelerator"], "CUDA")
        self.assertEqual(env["device"]["id"], "esp32-s3-n16r8")
        self.assertTrue(env["model"]["demo_mode"])


class TestMcuEstimator(unittest.TestCase):
    def test_builtin_profiles_count_and_fields(self) -> None:
        profiles = mcu_estimator.list_profiles()
        ids = {p["id"] for p in profiles}
        expected = {"esp32-s3-n16r8", "esp32-cam", "stm32h7", "rp2040", "cortex-m55-u55", "rpi-zero2w"}
        self.assertEqual(ids, expected)
        for p in profiles:
            for key in ("id", "name", "family", "clock_mhz", "sram_kb", "psram_kb", "ram_budget_kb", "rom_budget_kb", "macs_per_ms_int8", "macs_per_ms_fp32", "simd_note", "dsp_ms_base"):
                self.assertIn(key, p)

    def test_estimate_sources_and_custom_profile(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            run = Path(td)
            res_a = mcu_estimator.estimate_for_target("esp32-s3-n16r8", run_dir=run, imgsz=96)
            self.assertEqual(res_a["source"], "analytical")
            self.assertIn(res_a["budget_status"], ("PASS", "WARN", "EXCEEDS"))

            (run / "onnx_profile.json").write_text(json.dumps({
                "img_size": 128, "total_params": 1800000, "conv_macs": 80000000, "peak_pair_act_elems": 150000,
            }), encoding="utf-8")
            res_o = mcu_estimator.estimate_for_target("stm32h7", run_dir=run)
            self.assertEqual(res_o["source"], "onnx_profile")
            self.assertEqual(res_o["model_stats"]["imgsz"], 128)

            (run / "ei_profile.json").write_text(json.dumps({
                "target_id": "esp32-s3-n16r8",
                "int8": {"nn_latency_ms": 1200.0, "dsp_latency_ms": 10.0, "peak_ram_kb": 190.0, "flash_kb": 1800.0},
                "float32": {"nn_latency_ms": 4800.0, "dsp_latency_ms": 10.0, "peak_ram_kb": 600.0, "flash_kb": 7000.0},
            }), encoding="utf-8")
            res_e = mcu_estimator.estimate_for_target("esp32-s3-n16r8", run_dir=run)
            self.assertEqual(res_e["source"], "ei_profile")
            self.assertEqual(res_e["int8"]["total_latency_ms"], 1210.0)
            self.assertEqual(res_e["float32"]["budget_status"], "EXCEEDS")

            prof_path = run / "custom.json"
            prof_path.write_text(json.dumps({
                "id": "custom-mcu-1", "name": "Custom MCU", "family": "RISC-V",
                "clock_mhz": 160, "sram_kb": 512, "psram_kb": 0,
                "ram_budget_kb": 400, "rom_budget_kb": 2048,
                "macs_per_ms_int8": 12000, "macs_per_ms_fp32": 3000,
            }), encoding="utf-8")
            custom = mcu_estimator.load_custom_profile(prof_path)
            res_c = mcu_estimator.estimate_for_target("custom-mcu-1", imgsz=96, extra_profiles=[custom])
            self.assertEqual(res_c["target_id"], "custom-mcu-1")

            with self.assertRaises(ValueError):
                mcu_estimator.estimate_for_target("no-such-mcu")

    def test_estimate_all_targets_and_custom_override(self) -> None:
        all_est = mcu_estimator.estimate_all_targets(imgsz=96)
        self.assertEqual(len(all_est), 6)
        expected_ids = {"esp32-s3-n16r8", "esp32-cam", "stm32h7", "rp2040", "cortex-m55-u55", "rpi-zero2w"}
        self.assertEqual({item["target_id"] for item in all_est}, expected_ids)
        for item in all_est:
            for key in ("target_id", "name", "family", "clock_mhz", "source", "budget_status", "int8", "float32"):
                self.assertIn(key, item)
            for key in (
                "total_latency_ms", "nn_latency_ms", "dsp_latency_ms", "peak_ram_kb", "flash_kb",
                "ram_budget_pct", "rom_budget_pct", "fits_internal_sram", "needs_psram", "budget_status",
            ):
                self.assertIn(key, item["int8"])
            self.assertIn("total_latency_ms", item["float32"])
            self.assertIn("budget_status", item["float32"])

        override = {
            "id": "esp32-s3-n16r8", "name": "ESP32-S3 Custom", "family": "Xtensa LX7",
            "clock_mhz": 240, "sram_kb": 328.5, "psram_kb": 8192,
            "ram_budget_kb": 4096, "rom_budget_kb": 4096,
            "macs_per_ms_int8": 40000, "macs_per_ms_fp32": 10000, "dsp_ms_base": 12.0,
        }
        overridden = mcu_estimator.estimate_all_targets(imgsz=96, extra_profiles=[override])
        self.assertEqual(len(overridden), 6)
        by_id = {item["target_id"]: item for item in overridden}
        self.assertEqual(by_id["esp32-s3-n16r8"]["name"], "ESP32-S3 Custom")
        self.assertLess(
            by_id["esp32-s3-n16r8"]["int8"]["nn_latency_ms"],
            next(x for x in all_est if x["target_id"] == "esp32-s3-n16r8")["int8"]["nn_latency_ms"],
        )

    def test_load_custom_mcu_example_if_present(self) -> None:
        example_path = Path(__file__).resolve().parents[1] / "configs" / "custom_mcu_example.json"
        if not example_path.is_file():
            self.skipTest("configs/custom_mcu_example.json not present yet")
        prof = mcu_estimator.load_custom_profile(example_path)
        est = mcu_estimator.estimate_for_target(prof["id"], imgsz=96, extra_profiles=[prof])
        self.assertEqual(est["target_id"], prof["id"])
        self.assertIn(est["budget_status"], ("PASS", "WARN", "EXCEEDS"))


class TestParsers(unittest.TestCase):
    def test_parse_yolov5_and_yolov8_csv(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            v5 = Path(td) / "v5"
            v5.mkdir()
            (v5 / "results.csv").write_text(YOLOV5_CSV, encoding="utf-8")
            (v5 / "results.png").write_bytes(b"png")
            (v5 / "secret.txt").write_text("no", encoding="utf-8")
            p5 = parsers.parse_results_csv(v5, target_epochs=2)
            self.assertEqual(p5["arch"], "yolov5")
            self.assertEqual(p5["epochs_done"], 2)
            self.assertEqual(p5["epochs"][0]["epoch"], 1)
            self.assertEqual(p5["state"], "completed")
            self.assertEqual(p5["artifacts"], ["results.png"])

            v8 = Path(td) / "v8"
            v8.mkdir()
            (v8 / "results.csv").write_text(YOLOV8_CSV, encoding="utf-8")
            p8 = parsers.parse_results_csv(v8, target_epochs=10)
            self.assertEqual(p8["arch"], "yolov8_v11")
            self.assertEqual(p8["epochs_done"], 2)
            self.assertGreater(p8["epochs"][1]["train_dfl"], 0.0)
            self.assertEqual(p8["state"], "running")

    def test_corrupt_and_empty_csv(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            run = Path(td) / "bad"
            run.mkdir()
            res_empty = parsers.parse_results_csv(run)
            self.assertEqual(res_empty["state"], "waiting")
            self.assertEqual(res_empty["epochs"], [])

            (run / "results.csv").write_text("epoch,train/box_loss\n0,NaN\nbad,line\n", encoding="utf-8")
            res_bad = parsers.parse_results_csv(run)
            self.assertEqual(res_bad["epochs_done"], 0)
            self.assertEqual(res_bad["state"], "waiting")

    def test_discover_and_resolve_runs(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            r1 = root / "exp1"
            r1.mkdir()
            (r1 / "results.csv").write_text(YOLOV5_CSV, encoding="utf-8")
            runs = parsers.discover_runs(root)
            self.assertEqual(len(runs), 1)
            rid = runs[0]["run_id"]
            self.assertEqual(parsers.resolve_run_id(root, rid), r1.resolve())
            self.assertIsNone(parsers.resolve_run_id(root, "../../etc"))

    def test_demo_simulator(self) -> None:
        t = [0.0]
        sim5 = parsers.DemoRunSimulator(profile="yolov5n", target_epochs=5, seconds_per_epoch=1.0, clock=lambda: t[0])
        s1 = sim5.snapshot()
        self.assertTrue(s1["demo_mode"])
        self.assertEqual(s1["epochs_done"], 1)
        t[0] = 10.0
        s2 = sim5.snapshot()
        self.assertEqual(s2["state"], "completed")
        self.assertEqual(s2["epochs_done"], 5)

        sim8 = parsers.DemoRunSimulator(profile="yolov8n", target_epochs=4, seconds_per_epoch=1.0, clock=lambda: 0.0)
        self.assertEqual(sim8.snapshot()["arch"], "yolov8_v11")

    def test_demo_simulator_speed_jump_and_restart(self) -> None:
        t = [0.0]
        sim = parsers.DemoRunSimulator(
            profile="yolov5n", target_epochs=20, seconds_per_epoch=2.0,
            clock=lambda: t[0], speed_multiplier=99.0,
        )
        self.assertEqual(sim.speed_multiplier, 20.0)
        self.assertEqual(sim.set_speed(0.05), 0.25)
        self.assertEqual(sim.set_speed(50.0), 20.0)
        self.assertEqual(sim.set_speed(2.0), 2.0)

        t[0] = 3.0  # 3 * 2.0 = 6.0s elapsed -> epoch 1 + 3 = 4
        s_before = sim.snapshot()
        self.assertEqual(s_before["elapsed_s"], 6.0)
        self.assertEqual(s_before["epochs_done"], 4)

        # Changing speed must not jump elapsed progress backward or forward.
        self.assertEqual(sim.set_speed(5.0), 5.0)
        s_same = sim.snapshot()
        self.assertEqual(s_same["elapsed_s"], 6.0)
        self.assertEqual(s_same["epochs_done"], 4)

        t[0] = 4.0  # 6.0 + 1.0 * 5.0 = 11.0s -> epoch 1 + 5 = 6
        s_after = sim.snapshot()
        self.assertEqual(s_after["elapsed_s"], 11.0)
        self.assertEqual(s_after["epochs_done"], 6)

        sim.jump_to_end()
        s_end = sim.snapshot()
        self.assertEqual(s_end["state"], "completed")
        self.assertEqual(s_end["epochs_done"], 20)

        sim.restart()
        self.assertEqual(sim.speed_multiplier, 5.0)
        s_reset = sim.snapshot()
        self.assertEqual(s_reset["state"], "running")
        self.assertEqual(s_reset["elapsed_s"], 0.0)
        self.assertEqual(s_reset["epochs_done"], 1)


class TestCli(unittest.TestCase):
    def test_doctor_and_parser(self) -> None:
        buf = io.StringIO()
        with mock.patch("sys.stdout", buf):
            code = cli.main(["doctor"])
        self.assertEqual(code, 0)
        out = buf.getvalue()
        self.assertIn(__version__, out)
        self.assertIn("esp32-s3-n16r8", out)

        parser = cli._build_server_parser()
        args = parser.parse_args(["--demo", "--demo-profile", "yolov8n", "--target", "stm32h7", "--port", "6010", "--no-open"])
        self.assertTrue(args.demo)
        self.assertEqual(args.demo_profile, "yolov8n")
        self.assertEqual(args.target, "stm32h7")
        self.assertEqual(args.port, 6010)
        self.assertTrue(args.no_open)


if __name__ == "__main__":
    unittest.main()
