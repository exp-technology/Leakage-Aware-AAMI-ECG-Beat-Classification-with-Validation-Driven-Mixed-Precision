#!/usr/bin/env python3
# Diagnostic for the QKeras<->HLS mismatch found in verify_csim.py.
# For one model, compare agreement across input SCALES and two PRECISION configs:
#   - if agreement rises as input scale drops  -> datapath saturation (random
#     inputs unrealistic; real normalized ECG would match)
#   - if a wider precision fixes it             -> default accum precision overflow
# Prints a live table (run with python -u).
import os, sys, ctypes, shutil
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hls4ml_zcu102 as drv
from verify_csim import compile_dll, GPP

MODEL = os.environ.get("DIAG_MODEL", "qkeras_c4_c4_d4_o8_a6")
SCALES = [3.0, 1.0, 0.5, 0.25, 0.1, 0.05]
N = 300


def build(hls4ml, cfg_kind):
    qmodel = drv.load_qkeras_model(MODEL, drv._imports()[2])
    cfg = hls4ml.utils.config_from_keras_model(
        qmodel, granularity="name", backend="Vitis",
        default_precision=("ap_fixed<16,6>" if cfg_kind == "default"
                           else "ap_fixed<32,12>"))
    cfg["Model"]["ReuseFactor"] = 1
    cfg["Model"]["Strategy"] = "Resource"
    if cfg_kind == "wide":
        # widen every per-layer accumulator/result fallback too
        for lay in cfg.get("LayerName", {}).values():
            lay["Precision"] = {"result": "ap_fixed<32,12>"}
    out = os.path.join(drv.OUT_ROOT, f"{MODEL}_diag_{cfg_kind}")
    if os.path.isdir(out):
        shutil.rmtree(out, ignore_errors=True)
    hls_model = hls4ml.converters.convert_from_keras_model(
        qmodel, hls_config=cfg, backend="Vitis", io_type="io_stream",
        output_dir=out, part=drv.PART, clock_period=drv.CLOCK_PERIOD_NS)
    hls_model.write()
    dll = compile_dll(out)
    hls_model._top_function_lib = ctypes.cdll.LoadLibrary(dll)
    return qmodel, hls_model


def main():
    import hls4ml
    try:
        os.add_dll_directory(os.path.dirname(GPP))
    except Exception:
        pass
    rng = np.random.default_rng(7)
    base = rng.standard_normal((N, 256, 5)).astype(np.float32)

    print(f"model={MODEL}  N={N}")
    print(f"{'precision':10} " + " ".join(f"x{ s:<5}" for s in SCALES))
    print("-" * 60)
    for kind in ("default", "wide"):
        qmodel, hls_model = build(hls4ml, kind)
        cells = []
        for s in SCALES:
            X = np.ascontiguousarray(base * s)
            yq = qmodel.predict(X, verbose=0)
            yh = np.asarray(hls_model.predict(X)).reshape(yq.shape)
            agree = float(np.mean(np.argmax(yq, 1) == np.argmax(yh, 1))) * 100
            cells.append(f"{agree:5.1f}")
        print(f"{kind:10} " + " ".join(f"{c:>6}" for c in cells))
    print("\nReading: agreement % per (precision x input-scale).")
    print("Rising-left-to-right => saturation (real small ECG inputs would match).")
    print("'wide' >> 'default'  => default accumulator precision was overflowing.")


if __name__ == "__main__":
    main()
