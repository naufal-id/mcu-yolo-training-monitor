"""ONNX helpers for low-resolution YOLO deployment on MCUs.

Three tools, all optional-dependency aware (``pip install -e .[onnx]``):

* ``patch_yolov5_inhead_norm01``: scale the xywh columns of every YOLOv5 Detect
  head to 0..1 and insert ``Clip(0, 1)`` before each head ``Concat``.
* ``profile_onnx``: parameters, MACs, peak activation elements, shapes, opset.
* ``build_calibration_npy``: float32 NCHW [0, 1] calibration array from images.

Why the in-head patch exists: Edge Impulse BYOM converts the ONNX to a TFLite
int8 model. TFLite forces all inputs and the output of a ``Concat`` to share one
quantization scale. A YOLOv5 head concatenates pixel coordinates (0..imgsz)
with objectness and class probabilities (0..1), so the shared scale is about
imgsz/255 and every probability rounds to zero. Dividing the stride and
anchor_grid constants by ``imgsz`` and clipping to [0, 1] BEFORE the Concat puts
all columns on one scale. A single Mul after the final Concat cannot fix this,
because the collapse happens inside each Detect head.
"""

from __future__ import annotations

import argparse
import importlib
import json
import os
import random
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

ONNX_HINT = "Install optional dependencies: pip install -e .[onnx]"
PIL_HINT = "Install optional dependencies: pip install -e .[charts]  (or pip install -e .[full])"
IMAGE_EXTS = frozenset({".jpg", ".jpeg", ".png", ".bmp", ".webp"})
MAX_IMAGE_BYTES = 64 * 1024 * 1024
MAX_SCAN_FILES = 200_000
CLIP_MARKER = "norm01"
WEIGHT_OPS = frozenset(
    {"Conv", "ConvTranspose", "Gemm", "MatMul", "BatchNormalization", "PRelu", "InstanceNormalization"}
)


def _require(module: str, hint: str = ONNX_HINT) -> Any:
    """Import an optional module or raise an actionable RuntimeError."""
    try:
        return importlib.import_module(module)
    except ImportError as exc:
        raise RuntimeError(f"Missing optional dependency '{module}'. {hint}") from exc


def _check_imgsz(imgsz: int) -> int:
    if isinstance(imgsz, bool) or not isinstance(imgsz, int) or imgsz <= 0:
        raise ValueError(f"imgsz must be a positive integer, got {imgsz!r}.")
    return imgsz


# ---------------------------------------------------------------------------
# Graph helpers
# ---------------------------------------------------------------------------

def _producers(graph: Any) -> Dict[str, Any]:
    return {out: node for node in graph.node for out in node.output}


def _const_tensor(name: str, prod: Dict[str, Any], inits: Dict[str, Any]) -> Optional[Any]:
    """Return the TensorProto behind an initializer or Constant node, else None."""
    if name in inits:
        return inits[name]
    node = prod.get(name)
    if node is not None and node.op_type == "Constant":
        for attr in node.attribute:
            if attr.name == "value" and attr.HasField("t"):
                return attr.t
    return None


def _input_dims(graph: Any) -> List[Optional[int]]:
    """Static dims of the first real graph input (None for dynamic dims)."""
    init_names = {i.name for i in graph.initializer}
    real = [i for i in graph.input if i.name not in init_names]
    if not real:
        raise ValueError("Model has no runtime input.")
    return [d.dim_value if d.HasField("dim_value") and d.dim_value > 0 else None
            for d in real[0].type.tensor_type.shape.dim]


def _find_detect_heads(graph: Any) -> List[Tuple[int, Any, Any, Any]]:
    """Locate Detect heads: Concat(Mul<-Add, Mul<-Pow, Split|Slice)."""
    prod = _producers(graph)
    heads = []
    for idx, node in enumerate(graph.node):
        if node.op_type != "Concat" or len(node.input) != 3:
            continue
        p_xy, p_wh, p_cf = (prod.get(n) for n in node.input)
        if not (p_xy and p_wh and p_cf):
            continue
        if p_xy.op_type != "Mul" or p_wh.op_type != "Mul" or p_cf.op_type not in ("Split", "Slice"):
            continue
        has_add = any(prod.get(i) is not None and prod[i].op_type == "Add" for i in p_xy.input)
        has_pow = any(prod.get(i) is not None and prod[i].op_type == "Pow" for i in p_wh.input)
        if has_add and has_pow:
            heads.append((idx, node, p_xy, p_wh))
    return heads


def _already_patched(graph: Any) -> bool:
    prod = _producers(graph)
    for node in graph.node:
        if node.op_type == "Concat" and len(node.input) == 3:
            p0 = prod.get(node.input[0])
            if p0 is not None and p0.op_type == "Clip" and CLIP_MARKER in p0.name:
                return True
    return False


def _const_operand(mul: Any, data_op: str, prod: Dict[str, Any], inits: Dict[str, Any]) -> str:
    """Name of the constant operand of a Detect Mul whose other operand comes from ``data_op``."""
    if len(mul.input) != 2:
        raise ValueError(f"Mul '{mul.name}' must have 2 inputs, got {len(mul.input)}.")
    a, b = mul.input
    if prod.get(a) is not None and prod[a].op_type == data_op:
        const = b
    elif prod.get(b) is not None and prod[b].op_type == data_op:
        const = a
    else:
        raise ValueError(f"Mul '{mul.name}' has no '{data_op}' operand.")
    if _const_tensor(const, prod, inits) is None:
        raise ValueError(f"Operand '{const}' of '{mul.name}' is not an initializer or Constant.")
    return const


def _scale_const(name: str, factor: float, prod: Dict[str, Any], inits: Dict[str, Any],
                 seen: set, np: Any, numpy_helper: Any) -> None:
    """Multiply a constant tensor by ``factor`` in place (once per tensor)."""
    if name in seen:
        return
    tensor = _const_tensor(name, prod, inits)
    arr = numpy_helper.to_array(tensor)
    if arr.dtype.kind != "f":
        raise ValueError(f"Constant '{name}' has non-float dtype {arr.dtype}.")
    scaled = (arr.astype(np.float64) * factor).astype(arr.dtype)
    tensor.CopyFrom(numpy_helper.from_array(scaled, name=tensor.name))
    seen.add(name)


# ---------------------------------------------------------------------------
# Patch
# ---------------------------------------------------------------------------

def patch_yolov5_inhead_norm01(
    input_path: Any,
    output_path: Any,
    imgsz: int = 96,
    verify_with_ort: bool = True,
    verify_images: Optional[Sequence[Any]] = None,
) -> Dict[str, Any]:
    """Write a copy of a YOLOv5 ONNX with xywh in 0..1 and ``Clip(0, 1)`` before each head Concat.

    Detect heads (P3/P4/P5 or any subset) are found by graph pattern, not by
    count. Stride and anchor_grid constants are divided by ``imgsz``.
    With ``verify_with_ort`` the patched model is compared against the original
    (random inputs, or ``verify_images``) and every head Concat output is
    checked to stay inside [0, 1]; a failed check deletes the output file.

    Returns a report dict (heads, strides, opset, size, verification stats).
    """
    imgsz = _check_imgsz(imgsz)
    src, dst = Path(input_path), Path(output_path)
    if not src.is_file():
        raise FileNotFoundError(f"ONNX file not found: {src}")
    if src.resolve() == dst.resolve():
        raise ValueError("Output path must differ from input path.")
    np = _require("numpy")
    onnx = _require("onnx")
    if verify_with_ort:
        _require("onnxruntime")
    from onnx import TensorProto, helper, numpy_helper  # noqa: E402  (after _require)

    model = onnx.load(str(src))
    graph = model.graph
    if len(graph.output) != 1:
        raise ValueError(f"Expected exactly 1 graph output, got {len(graph.output)}.")
    opset = max((o.version for o in model.opset_import if o.domain in ("", "ai.onnx")), default=0)
    if opset < 11:
        raise ValueError(f"ONNX opset {opset} < 11: Clip with tensor min/max is unsupported.")
    out_t = graph.output[0].type.tensor_type
    if out_t.elem_type != TensorProto.FLOAT:
        raise ValueError(f"Expected FLOAT output dtype, got {out_t.elem_type}.")
    if len(out_t.shape.dim) != 3:
        raise ValueError("Expected a [batch, boxes, 5 + classes] output tensor.")
    dims = _input_dims(graph)
    if len(dims) == 4 and any(d is not None and d != imgsz for d in dims[2:]):
        raise ValueError(f"imgsz={imgsz} does not match model input H,W={dims[2:]}.")

    heads = _find_detect_heads(graph)
    if not heads:
        reason = "model already patched" if _already_patched(graph) else "no YOLOv5 Detect head pattern found"
        raise ValueError(f"Cannot patch: {reason}.")

    prod = _producers(graph)
    inits = {i.name: i for i in graph.initializer}
    taken = {n.name for n in graph.node} | set(prod) | set(inits)
    taken |= {v.name for v in list(graph.input) + list(graph.output) + list(graph.value_info)}
    suffix = 1
    while f"clip_min_{CLIP_MARKER}_{suffix}" in taken or f"clip_max_{CLIP_MARKER}_{suffix}" in taken:
        suffix += 1
    lo, hi = f"clip_min_{CLIP_MARKER}_{suffix}", f"clip_max_{CLIP_MARKER}_{suffix}"
    graph.initializer.append(numpy_helper.from_array(np.array(0.0, dtype=np.float32), name=lo))
    graph.initializer.append(numpy_helper.from_array(np.array(1.0, dtype=np.float32), name=hi))

    factor = 1.0 / float(imgsz)
    seen: set = set()
    inserts: Dict[int, List[Any]] = {}
    head_info: List[Dict[str, Any]] = []
    for k, (idx, concat, xy_mul, wh_mul) in enumerate(heads):
        xy_c = _const_operand(xy_mul, "Add", prod, inits)
        wh_c = _const_operand(wh_mul, "Pow", prod, inits)
        stride = float(numpy_helper.to_array(_const_tensor(xy_c, prod, inits)).reshape(-1)[0])
        _scale_const(xy_c, factor, prod, inits, seen, np, numpy_helper)
        _scale_const(wh_c, factor, prod, inits, seen, np, numpy_helper)
        clips = []
        for slot, tag in ((0, "xy"), (1, "wh")):
            src_name = concat.input[slot]
            out_name = f"{src_name}_clip01"
            clips.append(helper.make_node(
                "Clip", [src_name, lo, hi], [out_name], name=f"Clip_{tag}_{CLIP_MARKER}_h{k}_{suffix}"))
            concat.input[slot] = out_name
        inserts[idx] = clips
        head_info.append({"concat": concat.name, "stride": stride})

    nodes: List[Any] = []
    for idx, node in enumerate(graph.node):
        nodes.extend(inserts.get(idx, []))
        nodes.append(node)
    del graph.node[:]
    graph.node.extend(nodes)

    onnx.checker.check_model(model)
    dst.parent.mkdir(parents=True, exist_ok=True)
    onnx.save(model, str(dst))

    report: Dict[str, Any] = {
        "input": str(src), "output": str(dst), "imgsz": imgsz, "opset": opset,
        "heads_patched": len(heads), "heads": head_info,
        "size_mb": round(dst.stat().st_size / (1024 * 1024), 4), "verification": None,
    }
    if verify_with_ort:
        try:
            report["verification"] = _verify_patched(src, dst, imgsz, verify_images)
        except Exception:
            dst.unlink(missing_ok=True)
            raise
    return report


def _make_inputs(sess: Any, imgsz: int, images: Optional[Sequence[Any]], n_random: int, np: Any) -> List[Any]:
    shape = [d if isinstance(d, int) and d > 0 else None for d in sess.get_inputs()[0].shape]
    chans = shape[1] if len(shape) == 4 and shape[1] else 3
    if images:
        pil = _require("PIL.Image", PIL_HINT)
        batch = []
        for p in images:
            with pil.open(p) as im:
                rgb = im.convert("RGB").resize((imgsz, imgsz), pil.Resampling.BILINEAR)
            arr = np.asarray(rgb, dtype=np.float32) / 255.0
            batch.append(np.transpose(arr, (2, 0, 1))[None, ...].astype(np.float32))
        return batch
    rng = np.random.default_rng(0)
    return [rng.random((1, chans, imgsz, imgsz), dtype=np.float32) for _ in range(n_random)]


def _verify_patched(orig: Path, patched: Path, imgsz: int, images: Optional[Sequence[Any]],
                    n_random: int = 4) -> Dict[str, Any]:
    """Compare original vs patched outputs and check every head Concat stays in [0, 1]."""
    np = _require("numpy")
    onnx = _require("onnx")
    ort = _require("onnxruntime")
    from onnx import TensorProto, helper

    cpu = ["CPUExecutionProvider"]
    s0 = ort.InferenceSession(str(orig), providers=cpu)
    s1 = ort.InferenceSession(str(patched), providers=cpu)
    in_name, out_name = s0.get_inputs()[0].name, s0.get_outputs()[0].name
    inputs = _make_inputs(s0, imgsz, images, n_random, np)

    xy_tol = 1e-4 * max(1.0, imgsz / 96.0)
    max_xy = max_prob = 0.0
    g_min, g_max, rows = float("inf"), float("-inf"), 0
    for x in inputs:
        y0 = s0.run([out_name], {in_name: x})[0]
        y1 = s1.run([out_name], {in_name: x})[0]
        if y0.shape != y1.shape:
            raise AssertionError(f"Output shape changed: {y0.shape} -> {y1.shape}.")
        inside = np.all((y0[..., :4] >= 0.0) & (y0[..., :4] <= float(imgsz)), axis=-1)
        if np.any(inside):
            rows += int(inside.sum())
            err = np.abs(y1[..., :4] * float(imgsz) - y0[..., :4])[inside]
            max_xy = max(max_xy, float(err.max()))
        max_prob = max(max_prob, float(np.max(np.abs(y1[..., 4:] - y0[..., 4:]))))
        g_min, g_max = min(g_min, float(y1.min())), max(g_max, float(y1.max()))

    if rows == 0:
        raise AssertionError("No in-image boxes available to verify xywh scaling.")
    if g_min < -1e-6 or g_max > 1.0 + 1e-6:
        raise AssertionError(f"Patched output escaped [0, 1]: [{g_min:.4f}, {g_max:.4f}].")
    if max_xy > xy_tol or max_prob > 1e-5:
        raise AssertionError(f"Drift too high: xy_err={max_xy:.3e}, prob_err={max_prob:.3e}.")

    model = onnx.load(str(patched))
    prod = _producers(model.graph)
    names = []
    for node in model.graph.node:
        if node.op_type == "Concat" and len(node.input) == 3:
            p0 = prod.get(node.input[0])
            if p0 is not None and p0.op_type == "Clip" and CLIP_MARKER in p0.name:
                names.append(node.output[0])
                model.graph.output.append(helper.make_tensor_value_info(node.output[0], TensorProto.FLOAT, None))
    sess = ort.InferenceSession(model.SerializeToString(), providers=cpu)
    ranges = [[float("inf"), float("-inf")] for _ in names]
    for x in inputs:
        for r, arr in zip(ranges, sess.run(names, {in_name: x})):
            r[0], r[1] = min(r[0], float(arr.min())), max(r[1], float(arr.max()))
    for n, (lo, hi) in zip(names, ranges):
        if lo < -1e-6 or hi > 1.0 + 1e-6:
            raise AssertionError(f"Head Concat '{n}' escaped [0, 1]: [{lo:.4f}, {hi:.4f}].")
    return {
        "samples": len(inputs), "rows_checked": rows, "max_xy_err_px": max_xy, "max_prob_err": max_prob,
        "output_range": [g_min, g_max], "head_ranges": {n: r for n, r in zip(names, ranges)},
    }


# ---------------------------------------------------------------------------
# Profile
# ---------------------------------------------------------------------------

def _numel(shape: Sequence[Optional[int]]) -> Optional[int]:
    total = 1
    for d in shape:
        if d is None or d <= 0:
            return None
        total *= d
    return total


def profile_onnx(input_path: Any, output_json: Optional[Any] = None, imgsz: Optional[int] = None) -> Dict[str, Any]:
    """Static cost profile of an ONNX model (batch 1).

    ``params`` counts float weights feeding Conv/Gemm/MatMul/Norm nodes.
    ``conv_macs`` covers Conv and ConvTranspose; ``total_macs`` adds Gemm/MatMul
    with constant weights. ``peak_activation_elements`` is the largest sum of
    simultaneously live tensors in graph order (a lower bound for arena size).
    Dynamic H/W dims need ``imgsz``.
    """
    src = Path(input_path)
    if not src.is_file():
        raise FileNotFoundError(f"ONNX file not found: {src}")
    np = _require("numpy")
    onnx = _require("onnx")
    from onnx import numpy_helper

    model = onnx.load(str(src))
    graph = model.graph
    inits = {i.name: i for i in graph.initializer}
    prod = _producers(graph)
    runtime_inputs = [i for i in graph.input if i.name not in inits]
    if not runtime_inputs:
        raise ValueError("Model has no runtime input.")

    for vi in runtime_inputs:
        dims = vi.type.tensor_type.shape.dim
        for pos, d in enumerate(dims):
            if d.HasField("dim_value") and d.dim_value > 0:
                continue
            if pos == 0:
                d.dim_value = 1
            elif pos == 1 and len(dims) == 4:
                d.dim_value = 3
            elif imgsz:
                d.dim_value = int(imgsz)
            else:
                raise ValueError("Model has dynamic input dims; pass imgsz to fix them.")
    inferred = onnx.shape_inference.infer_shapes(model)

    shapes: Dict[str, List[Optional[int]]] = {}
    for vi in list(inferred.graph.input) + list(inferred.graph.value_info) + list(inferred.graph.output):
        if vi.type.HasField("tensor_type"):
            shapes[vi.name] = [d.dim_value if d.HasField("dim_value") and d.dim_value > 0 else None
                               for d in vi.type.tensor_type.shape.dim]

    weight_names: set = set()
    conv_macs = other_macs = unresolved = 0
    for node in graph.node:
        if node.op_type in WEIGHT_OPS:
            weight_names.update(n for n in node.input[1:] if n)
        if node.op_type not in ("Conv", "ConvTranspose", "Gemm", "MatMul") or len(node.input) < 2:
            continue
        w = _const_tensor(node.input[1], prod, inits)
        out_shape = shapes.get(node.output[0])
        in_shape = shapes.get(node.input[0])
        if w is None or out_shape is None or in_shape is None:
            unresolved += 1 if node.op_type in ("Conv", "ConvTranspose") else 0
            continue
        wd = list(w.dims)
        if node.op_type == "Conv" and len(wd) >= 3 and _numel(out_shape[1:]):
            conv_macs += _numel(out_shape[1:]) * wd[1] * _numel(wd[2:])
        elif node.op_type == "ConvTranspose" and len(wd) >= 3 and _numel(in_shape[1:]):
            conv_macs += _numel(in_shape[1:]) * wd[1] * _numel(wd[2:])
        elif node.op_type in ("Gemm", "MatMul") and len(wd) >= 2 and _numel(out_shape[1:]):
            k = wd[-2] if node.op_type == "MatMul" else (wd[-1] if _gemm_trans_b(node) else wd[-2])
            other_macs += _numel(out_shape[1:]) * k

    params = 0
    for name in weight_names:
        t = _const_tensor(name, prod, inits)
        if t is not None and numpy_helper.to_array(t).dtype.kind == "f":
            params += int(np.prod(t.dims)) if len(t.dims) else 1

    peak, unknown = _peak_activation(graph, shapes, prod)
    inp_shape = shapes.get(runtime_inputs[0].name, [])
    size_bytes = src.stat().st_size
    inp_size = inp_shape[2] if len(inp_shape) == 4 and inp_shape[2] == inp_shape[3] else None
    opset = max((o.version for o in model.opset_import if o.domain in ("", "ai.onnx")), default=0)
    profile: Dict[str, Any] = {
        "file": src.name,
        "onnx_bytes": size_bytes,
        "size_mb": round(size_bytes / (1024 * 1024), 4),
        "opset": opset,
        "ir_version": model.ir_version,
        "nodes": len(graph.node),
        "inputs": [{"name": v.name, "shape": shapes.get(v.name)} for v in runtime_inputs],
        "outputs": [{"name": v.name, "shape": shapes.get(v.name)} for v in graph.output],
        "imgsz": inp_size,
        "img_size": inp_size,
        "params": params,
        "total_params": params,
        "conv_macs": conv_macs,
        "total_macs": conv_macs + other_macs,
        "peak_activation_elements": peak,
        "peak_pair_act_elems": peak,
        "int8_weights_kb": round(params / 1024.0, 1),
        "fp32_weights_kb": round(params * 4.0 / 1024.0, 1),
        "unknown_shape_tensors": unknown,
        "unresolved_conv_nodes": unresolved,
    }
    if output_json is not None:
        out = Path(output_json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(profile, indent=2) + "\n", encoding="utf-8")
    return profile


def _gemm_trans_b(node: Any) -> bool:
    return any(a.name == "transB" and a.i == 1 for a in node.attribute)


def _peak_activation(graph: Any, shapes: Dict[str, List[Optional[int]]], prod: Dict[str, Any]) -> Tuple[int, int]:
    """Peak sum of live activation tensor elements and count of tensors with unknown size."""
    inits = {i.name for i in graph.initializer}
    last_use: Dict[str, int] = {}
    for idx, node in enumerate(graph.node):
        for name in node.input:
            last_use[name] = idx
    for out in graph.output:
        last_use[out.name] = len(graph.node)

    live: Dict[str, int] = {}
    unknown = 0
    for vi in graph.input:
        if vi.name not in inits:
            live[vi.name] = _numel(shapes.get(vi.name, [None])) or 0
    peak = sum(live.values())
    for idx, node in enumerate(graph.node):
        if node.op_type != "Constant":
            for out in node.output:
                size = _numel(shapes.get(out, [None]))
                if size is None:
                    unknown += 1
                    size = 0
                live[out] = size
        peak = max(peak, sum(live.values()))
        for name in [n for n in live if last_use.get(n, -1) <= idx]:
            del live[name]
    return peak, unknown


# ---------------------------------------------------------------------------
# Calibration
# ---------------------------------------------------------------------------

def _scan_images(root: Path) -> Tuple[List[Path], int]:
    """Regular image files under ``root`` (symlinks and oversized files skipped)."""
    found: List[Path] = []
    skipped = 0
    for dirpath, _dirs, files in os.walk(root, followlinks=False):
        for fname in files:
            if Path(fname).suffix.lower() not in IMAGE_EXTS:
                continue
            p = Path(dirpath) / fname
            try:
                if p.is_symlink() or p.stat().st_size > MAX_IMAGE_BYTES:
                    skipped += 1
                    continue
            except OSError:
                skipped += 1
                continue
            found.append(p)
            if len(found) >= MAX_SCAN_FILES:
                return sorted(found), skipped
    return sorted(found), skipped


def _load_chw(path: Path, imgsz: int, color_order: str, letterbox: bool, np: Any, pil: Any) -> Any:
    with pil.open(path) as im:
        im.load()
        rgb = im.convert("RGB")
    if letterbox:
        scale = min(imgsz / rgb.width, imgsz / rgb.height)
        w, h = max(1, round(rgb.width * scale)), max(1, round(rgb.height * scale))
        canvas = pil.new("RGB", (imgsz, imgsz), (114, 114, 114))
        canvas.paste(rgb.resize((w, h), pil.Resampling.BILINEAR), ((imgsz - w) // 2, (imgsz - h) // 2))
        rgb = canvas
    else:
        rgb = rgb.resize((imgsz, imgsz), pil.Resampling.BILINEAR)
    arr = np.asarray(rgb, dtype=np.float32) / 255.0
    if color_order == "BGR":
        arr = arr[..., ::-1]
    return np.ascontiguousarray(np.transpose(arr, (2, 0, 1)))


def build_calibration_npy(
    images_dir: Any,
    output_path: Any,
    imgsz: int = 96,
    max_samples: int = 200,
    seed: int = 42,
    color_order: str = "RGB",
    resize_mode: str = "squash",
) -> Dict[str, Any]:
    """Build a float32 ``[N, 3, imgsz, imgsz]`` array in [0, 1] for int8 calibration.

    Images are sampled deterministically (``seed``); unreadable files are
    skipped and counted. ``resize_mode`` is ``squash`` (match training that
    resizes without padding) or ``letterbox`` (aspect-preserving, gray pad).
    """
    imgsz = _check_imgsz(imgsz)
    color_order = str(color_order).upper()
    if color_order not in ("RGB", "BGR"):
        raise ValueError("color_order must be 'RGB' or 'BGR'.")
    if resize_mode not in ("squash", "letterbox"):
        raise ValueError("resize_mode must be 'squash' or 'letterbox'.")
    if max_samples <= 0:
        raise ValueError("max_samples must be > 0.")
    root, out = Path(images_dir), Path(output_path)
    if not root.is_dir():
        raise FileNotFoundError(f"Image directory not found: {root}")
    if out.suffix.lower() != ".npy":
        raise ValueError("Output path must end with .npy.")
    np = _require("numpy")
    pil = _require("PIL.Image", PIL_HINT)

    files, skipped = _scan_images(root)
    if not files:
        raise ValueError(f"No image files ({', '.join(sorted(IMAGE_EXTS))}) found in {root}.")
    random.Random(seed).shuffle(files)

    batch = []
    for path in files:
        if len(batch) >= max_samples:
            break
        try:
            batch.append(_load_chw(path, imgsz, color_order, resize_mode == "letterbox", np, pil))
        except (OSError, ValueError, SyntaxError, pil.DecompressionBombError):
            skipped += 1
    if not batch:
        raise ValueError(f"No readable images in {root}.")

    data = np.stack(batch).astype(np.float32)
    out.parent.mkdir(parents=True, exist_ok=True)
    np.save(str(out), data)
    return {
        "output": str(out), "shape": list(data.shape), "dtype": str(data.dtype), "samples": len(batch),
        "images_found": len(files), "skipped": skipped, "imgsz": imgsz, "color_order": color_order,
        "resize_mode": resize_mode, "min": float(data.min()), "max": float(data.max()),
    }


# ---------------------------------------------------------------------------
# CLI entrypoints (dispatched from mcu_yolo_monitor.cli)
# ---------------------------------------------------------------------------

def _run(prog: str, build: Callable[[argparse.ArgumentParser], None],
         handler: Callable[[argparse.Namespace], Dict[str, Any]], argv: Optional[Sequence[str]]) -> int:
    parser = argparse.ArgumentParser(prog=prog)
    build(parser)
    args = parser.parse_args(list(argv) if argv is not None else None)
    try:
        result = handler(args)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except (ValueError, RuntimeError, AssertionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


def run_patch_cli(argv: Optional[Sequence[str]] = None) -> int:
    """``mcu-train-monitor patch-onnx``: in-head norm01 patch. Returns a process exit code."""
    def build(p: argparse.ArgumentParser) -> None:
        p.description = "Scale YOLOv5 ONNX xywh to 0..1 and clip inside each Detect head (Edge Impulse BYOM int8)."
        p.add_argument("--input", "-i", required=True, help="Source YOLOv5 .onnx (pixel-space xywh).")
        p.add_argument("--output", "-o", help="Destination .onnx (default: <input>_norm01.onnx).")
        p.add_argument("--imgsz", type=int, default=96, help="Model input size, square (default: 96).")
        p.add_argument("--no-verify", action="store_true", help="Skip onnxruntime verification.")
        p.add_argument("--verify-images", nargs="*", default=None, help="Optional images for verification.")

    def handle(a: argparse.Namespace) -> Dict[str, Any]:
        src = Path(a.input)
        dst = Path(a.output) if a.output else src.with_name(src.stem + "_norm01.onnx")
        return patch_yolov5_inhead_norm01(src, dst, a.imgsz, not a.no_verify, a.verify_images or None)

    return _run("mcu-train-monitor patch-onnx", build, handle, argv)


def run_profile_cli(argv: Optional[Sequence[str]] = None) -> int:
    """``mcu-train-monitor profile-onnx``: static cost profile. Returns a process exit code."""
    def build(p: argparse.ArgumentParser) -> None:
        p.description = "Profile an ONNX model: params, MACs, peak activation elements, shapes, opset."
        p.add_argument("--input", "-i", required=True, help="Source .onnx file.")
        p.add_argument("--output-json", "-o", help="Write the profile to this JSON file (e.g. onnx_profile.json).")
        p.add_argument("--imgsz", type=int, default=None, help="Fix dynamic H,W dims to this size.")

    return _run("mcu-train-monitor profile-onnx", build,
                lambda a: profile_onnx(a.input, a.output_json, a.imgsz), argv)


def run_calib_cli(argv: Optional[Sequence[str]] = None) -> int:
    """``mcu-train-monitor make-calib``: calibration .npy builder. Returns a process exit code."""
    def build(p: argparse.ArgumentParser) -> None:
        p.description = "Build a float32 NCHW [0, 1] calibration .npy from a folder of images."
        p.add_argument("--images", "-i", required=True, help="Folder scanned recursively for images.")
        p.add_argument("--output", "-o", required=True, help="Destination .npy file.")
        p.add_argument("--imgsz", type=int, default=96, help="Square output size (default: 96).")
        p.add_argument("--max-samples", type=int, default=200, help="Maximum images (default: 200).")
        p.add_argument("--seed", type=int, default=42, help="Sampling seed (default: 42).")
        p.add_argument("--color-order", choices=("RGB", "BGR"), default="RGB", help="Channel order (default: RGB).")
        p.add_argument("--resize", choices=("squash", "letterbox"), default="squash", help="Resize mode.")

    return _run("mcu-train-monitor make-calib", build,
                lambda a: build_calibration_npy(a.images, a.output, a.imgsz, a.max_samples, a.seed,
                                                a.color_order, a.resize), argv)


__all__ = [
    "patch_yolov5_inhead_norm01", "profile_onnx", "build_calibration_npy",
    "run_patch_cli", "run_profile_cli", "run_calib_cli",
]
