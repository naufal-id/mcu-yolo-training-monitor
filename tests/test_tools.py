"""Unit tests for mcu_yolo_monitor.tools.onnx_norm01."""

from __future__ import annotations

import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mcu_yolo_monitor.tools import onnx_norm01 as mod  # noqa: E402

HAS_NUMPY = importlib.util.find_spec("numpy") is not None
HAS_ONNX = importlib.util.find_spec("onnx") is not None
HAS_ORT = importlib.util.find_spec("onnxruntime") is not None
HAS_PIL = importlib.util.find_spec("PIL") is not None


def _build_synthetic_yolov5_onnx(path: Path, imgsz: int = 96, num_classes: int = 3, opset: int = 13) -> Path:
    """Create a minimal 3-head YOLOv5-like Detect graph (output shape [1, N, 5+C])."""
    import numpy as np
    import onnx
    from onnx import TensorProto, helper, numpy_helper

    inits = []
    nodes = []
    head_outs = []
    strides = (8, 16, 32)
    na = 3
    nc_no = 5 + num_classes

    # Single Conv layer so profile_onnx reports non-zero params and conv_macs.
    w_conv = np.random.default_rng(7).normal(0.0, 0.05, size=(6, 3, 3, 3)).astype(np.float32)
    inits.append(numpy_helper.from_array(w_conv, name="stem_w"))
    nodes.append(helper.make_node("Conv", ["images", "stem_w"], ["stem_out"], pads=[1, 1, 1, 1], name="Conv_stem"))

    prev_tail = "stem_out"
    for k, stride in enumerate(strides):
        grid_n = max(1, imgsz // stride)
        anchors = np.full((1, na, 1, 1, 2), float(stride) * 1.5, dtype=np.float32)
        grid = np.zeros((1, na, grid_n, grid_n, 2), dtype=np.float32)
        yy, xx = np.meshgrid(np.arange(grid_n), np.arange(grid_n), indexing="ij")
        grid[..., 0] = xx
        grid[..., 1] = yy

        raw = np.zeros((1, na, grid_n, grid_n, nc_no), dtype=np.float32)
        # Mild raw values so sigmoid stays strictly interior and boxes fall inside [0, imgsz].
        raw[..., 0:2] = 0.0
        raw[..., 2:4] = -0.3
        raw[..., 4] = 0.5
        raw[..., 5:] = 0.2

        const_raw = f"h{k}_raw"
        inits.append(numpy_helper.from_array(raw, name=const_raw))
        inits.append(numpy_helper.from_array(grid, name=f"h{k}_grid"))
        inits.append(numpy_helper.from_array(np.array([stride], dtype=np.float32), name=f"h{k}_stride"))
        inits.append(numpy_helper.from_array(anchors, name=f"h{k}_anchor"))
        inits.append(numpy_helper.from_array(np.array(2.0, dtype=np.float32), name=f"h{k}_two"))
        inits.append(numpy_helper.from_array(np.array(-0.5, dtype=np.float32), name=f"h{k}_neg_half"))
        inits.append(numpy_helper.from_array(np.array([2, 2, nc_no - 4], dtype=np.int64), name=f"h{k}_splits"))
        inits.append(numpy_helper.from_array(np.array([1, na * grid_n * grid_n, nc_no], dtype=np.int64), name=f"h{k}_shape"))

        # Tie stem_out lightly via ReduceMean -> Add so graph stays connected to runtime input.
        if k == 0:
            nodes.append(helper.make_node("ReduceMean", [prev_tail], ["stem_mean"], axes=[1, 2, 3], keepdims=1, name="Mean_stem"))
            nodes.append(helper.make_node("Reshape", ["stem_mean", f"h{k}_rshape_1"], ["stem_bias"], name="Reshape_stem"))
            inits.append(numpy_helper.from_array(np.array([1, 1, 1, 1, 1], dtype=np.int64), name=f"h{k}_rshape_1"))
        nodes.append(helper.make_node("Add", [const_raw, "stem_bias"], [f"h{k}_in"], name=f"Add_in_{k}"))
        nodes.append(helper.make_node("Sigmoid", [f"h{k}_in"], [f"h{k}_sig"], name=f"Sig_{k}"))
        nodes.append(helper.make_node("Split", [f"h{k}_sig", f"h{k}_splits"], [f"h{k}_sxy", f"h{k}_swh", f"h{k}_scf"], axis=4, name=f"Split_{k}"))

        nodes.append(helper.make_node("Mul", [f"h{k}_sxy", f"h{k}_two"], [f"h{k}_xy2"], name=f"Mul_xy2_{k}"))
        nodes.append(helper.make_node("Add", [f"h{k}_xy2", f"h{k}_neg_half"], [f"h{k}_xy_off"], name=f"Add_xyo_{k}"))
        nodes.append(helper.make_node("Add", [f"h{k}_xy_off", f"h{k}_grid"], [f"h{k}_xy_g"], name=f"Add_xyg_{k}"))
        nodes.append(helper.make_node("Mul", [f"h{k}_xy_g", f"h{k}_stride"], [f"h{k}_xy_px"], name=f"Mul_xy_stride_{k}"))

        nodes.append(helper.make_node("Mul", [f"h{k}_swh", f"h{k}_two"], [f"h{k}_wh2"], name=f"Mul_wh2_{k}"))
        nodes.append(helper.make_node("Pow", [f"h{k}_wh2", f"h{k}_two"], [f"h{k}_wh_sq"], name=f"Pow_wh_{k}"))
        nodes.append(helper.make_node("Mul", [f"h{k}_wh_sq", f"h{k}_anchor"], [f"h{k}_wh_px"], name=f"Mul_wh_anchor_{k}"))

        nodes.append(helper.make_node("Concat", [f"h{k}_xy_px", f"h{k}_wh_px", f"h{k}_scf"], [f"h{k}_cat"], axis=4, name=f"Concat_h{k}"))
        nodes.append(helper.make_node("Reshape", [f"h{k}_cat", f"h{k}_shape"], [f"h{k}_flat"], name=f"Reshape_h{k}"))
        head_outs.append(f"h{k}_flat")

    nodes.append(helper.make_node("Concat", head_outs, ["output0"], axis=1, name="Concat_final"))
    total_boxes = sum(na * max(1, imgsz // s) ** 2 for s in strides)
    graph = helper.make_graph(
        nodes,
        "synthetic_yolov5",
        [helper.make_tensor_value_info("images", TensorProto.FLOAT, [1, 3, imgsz, imgsz])],
        [helper.make_tensor_value_info("output0", TensorProto.FLOAT, [1, total_boxes, nc_no])],
        initializer=inits,
    )
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", opset)])
    model.ir_version = 7
    onnx.checker.check_model(model)
    onnx.save(model, str(path))
    return path


class TestToolsCliAndErrors(unittest.TestCase):
    def test_cli_help_exits_zero(self) -> None:
        for fn in (mod.run_patch_cli, mod.run_profile_cli, mod.run_calib_cli):
            buf = io.StringIO()
            with redirect_stdout(buf), self.assertRaises(SystemExit) as ctx:
                fn(["--help"])
            self.assertEqual(ctx.exception.code, 0)
            self.assertIn("usage:", buf.getvalue().lower())

    def test_missing_file_returns_nonzero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = str(Path(tmp) / "nope.onnx")
            err = io.StringIO()
            with redirect_stderr(err):
                code1 = mod.run_patch_cli(["--input", missing])
            self.assertEqual(code1, 2)
            err = io.StringIO()
            with redirect_stderr(err):
                code2 = mod.run_profile_cli(["--input", missing])
            self.assertEqual(code2, 2)
            err = io.StringIO()
            with redirect_stderr(err):
                code3 = mod.run_calib_cli(["--images", missing, "--output", str(Path(tmp) / "out.npy")])
            self.assertEqual(code3, 2)

    def test_missing_optional_dep_raises_actionable_error(self) -> None:
        with mock.patch.object(mod.importlib, "import_module", side_effect=ImportError("no onnx")):
            with self.assertRaises(RuntimeError) as ctx:
                mod._require("onnx")
        self.assertIn("pip install -e .[onnx]", str(ctx.exception))


@unittest.skipUnless(HAS_NUMPY and HAS_ONNX and HAS_ORT, "requires numpy, onnx, onnxruntime")
class TestOnnxPatchAndProfile(unittest.TestCase):
    def test_patch_yolov5_inhead_norm01_and_verify(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            src = _build_synthetic_yolov5_onnx(tmp_dir / "tiny_v5.onnx", imgsz=96, num_classes=3)
            dst = tmp_dir / "tiny_v5_norm01.onnx"

            report = mod.patch_yolov5_inhead_norm01(src, dst, imgsz=96, verify_with_ort=True)
            self.assertTrue(dst.is_file())
            self.assertEqual(report["heads_patched"], 3)
            self.assertEqual(report["imgsz"], 96)
            v = report["verification"]
            self.assertIsNotNone(v)
            self.assertGreaterEqual(v["output_range"][0], -1e-6)
            self.assertLessEqual(v["output_range"][1], 1.0 + 1e-6)
            self.assertLess(v["max_xy_err_px"], 1e-4)
            self.assertLess(v["max_prob_err"], 1e-5)
            for hmin, hmax in v["head_ranges"].values():
                self.assertGreaterEqual(hmin, -1e-6)
                self.assertLessEqual(hmax, 1.0 + 1e-6)

            # Re-patching an already patched graph should fail cleanly.
            with self.assertRaises(ValueError):
                mod.patch_yolov5_inhead_norm01(dst, tmp_dir / "double.onnx", imgsz=96, verify_with_ort=False)

    def test_patch_supports_arbitrary_imgsz(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            src = _build_synthetic_yolov5_onnx(tmp_dir / "tiny_160.onnx", imgsz=160, num_classes=2)
            dst = tmp_dir / "tiny_160_norm01.onnx"
            report = mod.patch_yolov5_inhead_norm01(src, dst, imgsz=160, verify_with_ort=True)
            self.assertEqual(report["imgsz"], 160)
            self.assertEqual(report["heads_patched"], 3)

            with self.assertRaises(ValueError):
                mod.patch_yolov5_inhead_norm01(src, tmp_dir / "bad.onnx", imgsz=96, verify_with_ort=False)

    def test_profile_onnx_outputs_estimator_compatible_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            src = _build_synthetic_yolov5_onnx(tmp_dir / "prof.onnx", imgsz=96, num_classes=2)
            out_json = tmp_dir / "onnx_profile.json"
            prof = mod.profile_onnx(src, output_json=out_json)

            self.assertTrue(out_json.is_file())
            loaded = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(loaded["params"], prof["params"])
            self.assertEqual(loaded["total_params"], prof["params"])
            self.assertGreater(loaded["conv_macs"], 0)
            self.assertGreater(loaded["peak_activation_elements"], 0)
            self.assertEqual(loaded["peak_pair_act_elems"], loaded["peak_activation_elements"])
            self.assertEqual(loaded["imgsz"], 96)
            self.assertEqual(loaded["img_size"], 96)
            self.assertGreater(loaded["onnx_bytes"], 0)
            self.assertEqual(loaded["opset"], 13)


@unittest.skipUnless(HAS_NUMPY and HAS_PIL, "requires numpy and pillow")
class TestCalibrationBuilder(unittest.TestCase):
    def test_build_calibration_npy_squash_and_letterbox(self) -> None:
        import numpy as np
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp:
            img_dir = Path(tmp) / "imgs"
            img_dir.mkdir()
            for i, size in enumerate(((64, 48), (120, 80), (96, 96))):
                im = Image.new("RGB", size, (i * 80, 120, 200 - i * 40))
                im.save(img_dir / f"sample_{i}.png")
            # Invalid file should be skipped safely.
            (img_dir / "corrupt.jpg").write_bytes(b"not an image")

            out_sq = Path(tmp) / "calib_sq.npy"
            res_sq = mod.build_calibration_npy(img_dir, out_sq, imgsz=96, max_samples=2, seed=42, resize_mode="squash")
            arr_sq = np.load(out_sq)
            self.assertEqual(arr_sq.shape, (2, 3, 96, 96))
            self.assertEqual(arr_sq.dtype, np.float32)
            self.assertGreaterEqual(float(arr_sq.min()), 0.0)
            self.assertLessEqual(float(arr_sq.max()), 1.0)
            self.assertEqual(res_sq["samples"], 2)

            out_lb = Path(tmp) / "calib_lb.npy"
            res_lb = mod.build_calibration_npy(
                img_dir, out_lb, imgsz=64, max_samples=10, seed=42, color_order="BGR", resize_mode="letterbox"
            )
            arr_lb = np.load(out_lb)
            self.assertEqual(arr_lb.shape, (3, 3, 64, 64))
            self.assertEqual(res_lb["skipped"], 1)
            self.assertEqual(res_lb["color_order"], "BGR")


if __name__ == "__main__":
    unittest.main()
