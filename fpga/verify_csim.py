#!/usr/bin/env python3
# ============================================================
# verify_csim.py  (paper Step 4: functional equivalence QKeras <-> HLS C)
#
# hls4ml's host compile() uses build_lib.sh + .so (Linux/Mac only). On Windows
# we replicate it: compile firmware/myproject.cpp + myproject_bridge.cpp into a
# DLL with the conda MinGW g++, load it via ctypes, attach to the ModelGraph,
# then run hls_model.predict() and compare to QKeras on the SAME inputs.
#
# This is C-simulation (csim): it runs the generated HLS C++ inference and
# checks it numerically matches the QKeras model the hardware is derived from.
# Equivalence depends on precision (the model), not ReuseFactor, so each of the
# 5 Pareto models is checked once at rf=1.
#
#   conda run -n ecg-fpga python fpga/verify_csim.py
# ============================================================
import os
import sys
import ctypes
import subprocess
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hls4ml_zcu102 as drv          # reuse config + loaders from the main script

GPP = os.environ.get("ECG_GPP", os.path.join(
    os.path.expanduser("~"), ".conda", "envs", "ecg-fpga",
    "Library", "mingw-w64", "bin", "g++.exe"))
N_SAMPLES = 500
SEED = 1234
MODELS = drv.DEFAULT_MODELS


def compile_dll(out_dir, project="myproject"):
    """Replicate build_lib.sh with MinGW g++ -> a loadable Windows DLL."""
    fw = os.path.join(out_dir, "firmware")
    weights = os.path.join(fw, "weights").replace("\\", "/")
    inc = os.path.join(fw, "ap_types").replace("\\", "/")
    common = [GPP, "-O3", "-std=c++14", f"-I{inc}",
              f'-DWEIGHTS_DIR="{weights}"']
    o1 = os.path.join(out_dir, f"{project}.o")
    o2 = os.path.join(out_dir, f"{project}_bridge.o")
    dll = os.path.join(fw, f"{project}.dll")
    cmds = [
        common + ["-c", os.path.join("firmware", f"{project}.cpp"), "-o", o1],
        common + ["-c", f"{project}_bridge.cpp", "-o", o2],
        [GPP, "-O3", "-shared", "-static-libgcc", "-static-libstdc++",
         o1, o2, "-o", dll],
    ]
    # MinGW g++ needs its own bin/ on PATH to find cc1plus + runtime DLLs,
    # otherwise it exits 1 with no output.
    env = dict(os.environ)
    env["PATH"] = os.path.dirname(GPP) + os.pathsep + env.get("PATH", "")
    for c in cmds:
        r = subprocess.run(c, cwd=out_dir, text=True, env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if r.returncode != 0:
            raise RuntimeError(f"g++ failed:\n{' '.join(c)}\n{r.stdout[-3000:]}")
    for o in (o1, o2):
        try:
            os.remove(o)
        except OSError:
            pass
    return dll


def main():
    import hls4ml
    from tensorflow.keras.models import load_model          # noqa
    _, _, load_pareto_model = drv._imports()

    if not os.path.exists(GPP):
        sys.exit(f"g++ not found at {GPP}; set ECG_GPP")
    # Let ctypes resolve any MinGW runtime DLLs the compiled lib pulls in.
    try:
        os.add_dll_directory(os.path.dirname(GPP))
    except (AttributeError, OSError):
        pass

    rng = np.random.default_rng(SEED)
    print(f"{'model':24} {'agree%':>7} {'max_dlogit':>11} {'mean_dlogit':>12} status")
    print("-" * 64)
    results = []
    for mname in MODELS:
        out_dir = os.path.join(drv.OUT_ROOT, f"{mname}_csim")
        try:
            import shutil
            if os.path.isdir(out_dir):
                shutil.rmtree(out_dir, ignore_errors=True)
            qmodel = drv.load_qkeras_model(mname, load_pareto_model)
            hls_model = drv.convert(qmodel, hls4ml, "Vitis", 1, out_dir)
            hls_model.write()

            dll = compile_dll(out_dir)
            hls_model._top_function_lib = ctypes.cdll.LoadLibrary(dll)

            # input shape (256, 5); randn exercises the quantizer ranges
            X = rng.standard_normal((N_SAMPLES, 256, 5)).astype(np.float32)
            yq = qmodel.predict(X, verbose=0)
            yh = hls_model.predict(np.ascontiguousarray(X))
            yh = np.asarray(yh).reshape(yq.shape)

            agree = float(np.mean(np.argmax(yq, 1) == np.argmax(yh, 1))) * 100
            dmax = float(np.max(np.abs(yq - yh)))
            dmean = float(np.mean(np.abs(yq - yh)))
            status = "OK" if agree >= 99.0 else "CHECK"
            print(f"{mname:24} {agree:>7.2f} {dmax:>10.4f} {dmean:>11.5f} {status}")
            results.append((mname, agree, dmax, dmean, status))
        except Exception as e:
            print(f"{mname:24}  ERROR: {type(e).__name__}: {e}")
            results.append((mname, None, None, None, f"ERROR: {e}"))

    ok = sum(1 for r in results if r[4] == "OK")
    print(f"\n{ok}/{len(results)} models match QKeras (argmax agreement >= 99%).")


if __name__ == "__main__":
    main()
