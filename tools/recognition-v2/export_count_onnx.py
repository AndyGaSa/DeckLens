"""Export each candidate using basic ARM64 OpenCV DNN operators; verify parity."""
import argparse
import json
import time
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import cv2 as cv
import numpy as np

from quantity_model_v2 import SIDE, cnn_logits, features, linear_logits, probabilities


def graph(kind, w):
    import onnx
    from onnx import TensorProto, helper as h, numpy_helper

    def init(name, data):
        return numpy_helper.from_array(np.ascontiguousarray(data, dtype=np.float32), name)

    if kind == "linear":
        # Fold normalization into the affine layer, to keep DNN deployment simple.
        coef = w["linear_w"] / w["feature_std"][:,None]
        bias = w["linear_b"] - w["feature_mean"] @ coef
        t = float(w["linear_temperature"])
        inp = [1, coef.shape[0]]
        nodes = [h.make_node("Gemm", ["stack", "w", "b"], ["logits"], transB=1)]
        initial = [init("w", coef.T/t), init("b", bias/t)]
    else:
        conv = w["cnn_conv"].T.reshape(-1, 1, 5, 5)
        t = float(w["cnn_temperature"])
        # NumPy's pooled tensor flattens HWC. Reorder the dense coefficients to
        # NCHW rather than adding a transpose in the ARM runtime.
        dense = w["cnn_w"].reshape(5, 5, len(conv), 4).transpose(2, 0, 1, 3).reshape(-1, 4)
        inp = [1, 1, SIDE, SIDE]
        nodes = [
            h.make_node("Conv", ["stack", "kernel", "conv_bias"], ["conv"],
                        kernel_shape=[5, 5], strides=[2, 2]),
            h.make_node("Relu", ["conv"], ["relu"]),
            h.make_node("AveragePool", ["relu"], ["pool"], kernel_shape=[3, 3], strides=[3, 3]),
            h.make_node("Flatten", ["pool"], ["flat"], axis=1),
            h.make_node("Gemm", ["flat", "w", "b"], ["logits"], transB=1),
        ]
        initial = [init("kernel", conv), init("conv_bias", w["cnn_conv_b"]),
                   init("w", dense.T/t), init("b", w["cnn_b"]/t)]
    nodes.append(h.make_node("Softmax", ["logits"], ["probabilities"], axis=1))
    g = h.make_graph(nodes, "DeckLens synthetic "+kind,
                     [h.make_tensor_value_info("stack", TensorProto.FLOAT, inp)],
                     [h.make_tensor_value_info("probabilities", TensorProto.FLOAT, [1,4])],
                     initializer=initial)
    model = h.make_model(g, producer_name="DeckLens", opset_imports=[h.make_operatorsetid("", 13)])
    model.ir_version = 8
    for key, value in (("domain", "synthetic"), ("auto_rollout", "never"),
                       ("preprocessing", "float32 features" if kind == "linear" else "gray float32 / 255 - 0.5 NCHW")):
        m = model.metadata_props.add()
        m.key, m.value = key, value
    onnx.checker.check_model(model)
    return model


def export(weights, destination):
    import onnx
    cv.setNumThreads(1)
    rng = np.random.default_rng(719)
    destination.mkdir(parents=True, exist_ok=True)
    stats = {}
    for kind in ("linear", "cnn"):
        target = destination / (kind+".onnx")
        tmp = destination / (kind+".onnx.tmp")
        try:
            onnx.save_model(graph(kind, weights), str(tmp))
            net = cv.dnn.readNetFromONNX(np.frombuffer(tmp.read_bytes(), np.uint8))
            worst = 0.
            for _ in range(10):
                demo = rng.integers(0, 256, (SIDE, SIDE), np.uint8)
                if kind == "cnn":
                    x = demo[None,None].astype(np.float32) / 255. - .5
                    p = probabilities(cnn_logits(demo[None], weights), weights["cnn_temperature"])
                else:
                    x = features(demo)[None]
                    p = probabilities(linear_logits(x, weights), weights["linear_temperature"])
                net.setInput(x)
                actual = net.forward()
                np.testing.assert_allclose(actual, p, rtol=2e-5, atol=2e-6)
                worst = max(worst, float(np.max(np.abs(actual-p))))
            tmp.replace(target)
            times = []
            for _ in range(250):
                start = time.perf_counter_ns()
                net.setInput(x)
                net.forward()
                times.append((time.perf_counter_ns()-start) / 1e6)
            stats[kind] = {"onnx_bytes": target.stat().st_size, "max_parity_error": worst,
                           "opencv_dnn_median_ms": float(np.median(times)),
                           "opencv_dnn_p95_ms": float(np.percentile(times, 95)),
                           "crop_and_features_included": False}
            print(f"{kind}: {target.stat().st_size} bytes, max CPU parity error {worst:.2g}")
        finally:
            tmp.unlink(missing_ok=True)
    (destination/"onnx-profile.json").write_text(json.dumps(stats, indent=2)+"\n")
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weights", type=Path)
    parser.add_argument("--out", type=Path, default=Path("cache/recognition-v2/onnx"))
    args = parser.parse_args()
    with np.load(args.weights, allow_pickle=False) as data:
        export(dict(data.items()), args.out)


if __name__ == "__main__":
    main()
