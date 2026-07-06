#!/usr/bin/env python3
# Find the minimal default precision that makes HLS match QKeras (100% argmax),
# so the re-run sweep uses right-sized (not inflated) accumulators.
# Tests on the most bit-growth-demanding model by default.
import os, sys, ctypes, shutil
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hls4ml_zcu102 as drv
from verify_csim import compile_dll, GPP

MODEL = os.environ.get("DIAG_MODEL", "qkeras_c6_c6_d8_o8_a6")
PRECS = ["ap_fixed<16,6>", "ap_fixed<20,8>", "ap_fixed<22,10>",
         "ap_fixed<24,10>", "ap_fixed<26,12>", "ap_fixed<28,12>", "ap_fixed<32,12>"]
SCALES = [3.0, 1.0, 0.25]
N = 300


def test(hls4ml, prec, base, idx):
    qmodel = drv.load_qkeras_model(MODEL, drv._imports()[2])
    cfg = hls4ml.utils.config_from_keras_model(
        qmodel, granularity="name", backend="Vitis", default_precision=prec)
    cfg["Model"]["ReuseFactor"] = 1
    cfg["Model"]["Strategy"] = "Resource"
    # unique dir per precision: the previous DLL stays loaded (locked) in-process
    out = os.path.join(drv.OUT_ROOT, f"{MODEL}_prec{idx}")
    if os.path.isdir(out):
        shutil.rmtree(out, ignore_errors=True)
    hls_model = hls4ml.converters.convert_from_keras_model(
        qmodel, hls_config=cfg, backend="Vitis", io_type="io_stream",
        output_dir=out, part=drv.PART, clock_period=drv.CLOCK_PERIOD_NS)
    hls_model.write()
    hls_model._top_function_lib = ctypes.cdll.LoadLibrary(compile_dll(out))
    res = []
    for s in SCALES:
        X = np.ascontiguousarray(base * s)
        yq = qmodel.predict(X, verbose=0)
        yh = np.asarray(hls_model.predict(X)).reshape(yq.shape)
        res.append(float(np.mean(np.argmax(yq, 1) == np.argmax(yh, 1))) * 100)
    return res


def main():
    import hls4ml
    try:
        os.add_dll_directory(os.path.dirname(GPP))
    except Exception:
        pass
    base = np.random.default_rng(7).standard_normal((N, 256, 5)).astype(np.float32)
    print(f"model={MODEL}  scales={SCALES}")
    print(f"{'precision':16} " + " ".join(f"x{s:<5}" for s in SCALES))
    print("-" * 44)
    for idx, p in enumerate(PRECS):
        r = test(hls4ml, p, base, idx)
        flag = "  <-- 100% all" if all(a >= 99.9 for a in r) else ""
        print(f"{p:16} " + " ".join(f"{a:5.1f}" for a in r) + flag)


if __name__ == "__main__":
    main()
