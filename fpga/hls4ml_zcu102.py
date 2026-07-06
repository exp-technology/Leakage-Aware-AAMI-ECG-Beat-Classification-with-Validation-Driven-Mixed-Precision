#!/usr/bin/env python3
# ============================================================
# hls4ml_zcu102.py
#
# AAMI-Pareto-ECG-FPGA : Hardware-stage refinement (Section 7 of the paper)
#
# Converts the 5 software-stage Pareto QKeras candidates in
#   run5_top5_pareto_full_train/models/
# into HLS / FPGA implementations for the Xilinx ZCU102 board, sweeping
# ReuseFactor in {1, 2, 4, 8}, and collects HLS core latency + resource +
# (optional) power metrics into a single CSV.
#
# Three stages, controlled by --stage:
#   0  convert + compile + numeric validation vs 1QKeras   (NO Vivado needed)
#   1  + C-synthesis (csynth)  -> latency / LUT / FF / BRAM / DSP estimates  (needs Vitis/Vivado HLS)
#   2  + Vivado logic synth + bitstream + PYNQ driver for the board          (needs full Vivado)
#
# Run stage 0 first on any machine to prove the conversion is numerically
# safe, THEN move to a Linux box with Xilinx tools for stages 1-2.
#
# Usage examples:
#   python fpga/hls4ml_zcu102.py --stage 0
#   python fpga/hls4ml_zcu102.py --stage 1 --reuse 1 2 4 8
#   python fpga/hls4ml_zcu102.py --stage 2 --models qkeras_c4_c4_d4_o8_a6 --reuse 8
# ============================================================

import os
import sys
import json
import glob
import shutil
import argparse
import traceback

import numpy as np

# ------------------------------------------------------------
# Paths / target configuration  -- EDIT HERE if your layout differs
# ------------------------------------------------------------
REPO_ROOT   = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS_DIR  = os.path.join(REPO_ROOT, "run5_top5_pareto_full_train", "models")
# HLS build dirs must live OUTSIDE OneDrive: OneDrive locks/syncs files and Vitis +
# hls4ml fail with PermissionError when re-creating ap_types/nnet_utils. Default to a
# local non-synced folder; override with ECG_HLS_OUT.
OUT_ROOT    = os.environ.get("ECG_HLS_OUT",
                             os.path.join(os.path.expanduser("~"), "hls_ecg_projects"))
RESULTS_CSV = os.path.join(REPO_ROOT, "fpga", "hardware_results.csv")

# Where the preprocessed test arrays live (produced by the Colab notebook).
# Used ONLY for the Tahap-0 numeric check; stages 1-2 do not need it.
# Point this at a folder containing X_test.npy / y_test.npy / class_names.npy.
DATA_DIR = os.environ.get("ECG_DATA_DIR",
                          os.path.join(REPO_ROOT, "data", "processed_rr_channels"))

# ZCU102 target. The board string drives part selection in the
# VivadoAccelerator backend; PART is used directly for plain Vivado/Vitis backends.
# Target switched to the AMD Kria KV260 (device XCK26). Unlike ZU9 (ZCU102), the
# XCK26 IS covered by the free Vivado BASIC license, so we synthesize directly on
# the real target part — no proxy needed. Override with ECG_PART if desired.
BOARD = "kv260"
PART  = os.environ.get("ECG_PART", "xck26-sfvc784-2LV-c")
CLOCK_PERIOD_NS = 5.0          # 200 MHz. Paper computes Latency_core = cycles * T_clock.

# Default fabric precision for anything QKeras did NOT pin (e.g. pooling,
# accumulators). QKeras-quantized layers override this automatically.
# NOTE: the original ap_fixed<16,6> OVERFLOWED the accumulators -> HLS output did
# NOT match QKeras (verified via fpga/verify_csim.py + find_precision.py). The
# minimal default that gives 100% argmax agreement on the worst-case model
# (c6_c6_d8) is ap_fixed<22,10>; we use <24,10> for a small safety margin.
DEFAULT_PRECISION = "ap_fixed<24,10>"

# The 5 Pareto candidates (filenames without extension). Empty -> auto-discover.
DEFAULT_MODELS = [
    "qkeras_c6_c6_d8_o8_a6",
    "qkeras_c6_c6_d4_o8_a6",
    "qkeras_c8_c4_d6_o8_a4",
    "qkeras_c6_c4_d4_o8_a6",
    "qkeras_c4_c4_d4_o8_a6",
]
# NOTE: hls4ml constrains ReuseFactor to divisors of each layer's multiplication
# count. For this architecture the first conv only accepts {1,5,25,50,100,200,400},
# so the paper's {1,2,4,8} get silently clamped. These are valid, meaningful points
# from most-parallel/fast (1) to most-serial/resource-light (100).
DEFAULT_REUSE = [1, 5, 25, 100]


# ------------------------------------------------------------
# Lazy imports so that `--help` works without TF/hls4ml installed
# ------------------------------------------------------------
def _imports():
    import tensorflow as tf
    import hls4ml
    # The Pareto .h5 files are Keras-3 / qkeras-v3; we rebuild them in
    # qkeras-0.9 and transfer weights (see load_pareto_model.py).
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from load_pareto_model import load_pareto_model
    return tf, hls4ml, load_pareto_model


def load_qkeras_model(name, load_pareto_model):
    model, _cfg = load_pareto_model(name, MODELS_DIR)
    return model


def try_load_test_data():
    """Return (X_test, y_test, class_names) or (None, None, None) if absent."""
    try:
        X = np.load(os.path.join(DATA_DIR, "X_test.npy"))
        y = np.load(os.path.join(DATA_DIR, "y_test.npy"))
        cn = [str(c) for c in np.load(os.path.join(DATA_DIR, "class_names.npy"),
                                      allow_pickle=True)]
        return X.astype(np.float32), y, cn
    except Exception:
        return None, None, None


# ------------------------------------------------------------
# hls4ml conversion
# ------------------------------------------------------------
def build_hls_config(model, hls4ml, backend, reuse):
    cfg = hls4ml.utils.config_from_keras_model(
        model, granularity="name", backend=backend,
        default_precision=DEFAULT_PRECISION,
    )
    cfg["Model"]["ReuseFactor"] = reuse
    cfg["Model"]["Strategy"] = "Resource"   # Resource scales better than Latency for Conv1D(256)
    # Per-layer reuse + a softmax-free output: nothing else to special-case.
    for layer in cfg.get("LayerName", {}).values():
        layer["ReuseFactor"] = reuse
    return cfg


def convert(model, hls4ml, backend, reuse, out_dir):
    cfg = build_hls_config(model, hls4ml, backend, reuse)
    kwargs = dict(
        hls_config=cfg,
        backend=backend,
        io_type="io_stream",                 # MANDATORY for Conv1D length 256
        output_dir=out_dir,
        clock_period=CLOCK_PERIOD_NS,
    )
    if backend == "VivadoAccelerator":
        kwargs["board"] = BOARD              # part inferred from board
    else:
        kwargs["part"] = PART
    return hls4ml.converters.convert_from_keras_model(model, **kwargs)


# ------------------------------------------------------------
# Stage 0 : numeric validation (no Xilinx tools)
# ------------------------------------------------------------
def numeric_check(model, hls_model, X, y, n=2000):
    from sklearn.metrics import f1_score, accuracy_score
    hls_model.compile()
    Xs = X[:n]
    q = np.argmax(model.predict(Xs, verbose=0), axis=1)
    h = np.argmax(hls_model.predict(np.ascontiguousarray(Xs)), axis=1)
    agree = float(np.mean(q == h))
    row = {"agree_qkeras_vs_hls": round(agree, 4)}
    if y is not None:
        yt = y[:n]
        row["acc_qkeras"] = round(accuracy_score(yt, q), 4)
        row["acc_hls"]    = round(accuracy_score(yt, h), 4)
        row["macroF1_qkeras"] = round(f1_score(yt, q, average="macro"), 4)
        row["macroF1_hls"]    = round(f1_score(yt, h, average="macro"), 4)
    return row


# ------------------------------------------------------------
# Report parsing (stages 1-2)
# ------------------------------------------------------------
def parse_report(hls4ml, out_dir):
    row = {}
    try:
        rep = hls4ml.report.parse_vivado_report(out_dir)
    except Exception:
        rep = None
    if not rep:
        return row
    csr = rep.get("CSynthesisReport", {}) if isinstance(rep, dict) else {}
    # Latency
    best = csr.get("BestLatency") or csr.get("WorstLatency")
    if best not in (None, "undef"):
        try:
            cyc = int(best)
            row["hls_cycles"] = cyc
            row["latency_core_us"] = round(cyc * CLOCK_PERIOD_NS / 1000.0, 3)
        except (TypeError, ValueError):
            pass
    for k_src, k_dst in [("EstimatedClockPeriod", "clk_est_ns"),
                         ("LUT", "LUT"), ("FF", "FF"),
                         ("BRAM_18K", "BRAM_18K"), ("DSP48E", "DSP"),
                         ("DSP", "DSP")]:
        if k_src in csr:
            row[k_dst] = csr[k_src]
    return row


# ------------------------------------------------------------
# Main per-candidate driver
# ------------------------------------------------------------
def run(stage, models, reuse_list, n_check):
    tf, hls4ml, load_pareto_model = _imports()
    print(f"hls4ml {hls4ml.__version__}  |  stage={stage}  |  "
          f"board={BOARD} part={PART} clk={CLOCK_PERIOD_NS}ns")

    backend = "VivadoAccelerator" if stage >= 2 else "Vitis"
    os.makedirs(OUT_ROOT, exist_ok=True)

    X, y, class_names = (None, None, None)
    if stage == 0:
        X, y, class_names = try_load_test_data()
        if X is None:
            print(f"[warn] No test data under {DATA_DIR} -> skipping numeric check.\n"
                  f"       Set ECG_DATA_DIR to the folder with X_test.npy.")

    # Resume support: preload any rows already in the CSV so a re-launched sweep
    # keeps finished results and skips configs that already completed.
    rows_by_key = load_existing_rows()
    total = len(models) * len(reuse_list)
    idx = 0
    for mname in models:
        for rf in reuse_list:
            idx += 1
            tag = f"{mname}_rf{rf}"
            key = (mname, str(rf))
            out_dir = os.path.join(OUT_ROOT, tag)
            prev = rows_by_key.get(key)
            if prev and _already_done(prev, stage):
                print(f"\n[{idx}/{total}] === {tag} ===  SKIP (already done)")
                continue
            row = {"model": mname, "reuse": rf, "backend": backend}
            print(f"\n[{idx}/{total}] === {tag} ===")
            try:
                # Start from a clean project dir so a stale build_prj.tcl (e.g. an
                # old part baked in from a previous run) can never be reused.
                if os.path.isdir(out_dir):
                    shutil.rmtree(out_dir, ignore_errors=True)

                model = load_qkeras_model(mname, load_pareto_model)
                hls_model = convert(model, hls4ml, backend, rf, out_dir)
                # Always (re)generate the HLS C++ project from the current graph.
                hls_model.write()

                if stage == 0:
                    row["project_written"] = os.path.isdir(
                        os.path.join(out_dir, "firmware"))
                    print("    converted + project written:",
                          row["project_written"])
                    if X is not None:
                        try:
                            row.update(numeric_check(model, hls_model, X, y, n_check))
                            print("   ", {k: row[k] for k in row if k not in
                                          ("model", "reuse", "backend")})
                        except Exception as ce:
                            row["numeric_check"] = f"skipped: {type(ce).__name__}: {ce}"
                            print("    [warn] numeric check skipped (needs a C++ "
                                  "compiler, e.g. g++/MSVC):", ce)

                if stage >= 1:
                    print("    building (this is slow) ...")
                    if backend == "VivadoAccelerator":
                        hls_model.build(csim=False, synth=True, vsynth=True,
                                        export=True, bitfile=True)
                    else:
                        hls_model.build(csim=False, synth=True, vsynth=False)
                    row.update(parse_report(hls4ml, out_dir))
                    print("   ", {k: row[k] for k in row if k not in
                                   ("model", "reuse", "backend")})

                row["status"] = "ok"
            except Exception as e:
                row["status"] = f"ERROR: {type(e).__name__}: {e}"
                print("    !! FAILED:", row["status"])
                traceback.print_exc()
            rows_by_key[key] = row
            _save_csv(list(rows_by_key.values()))

    print(f"\nDone. Results -> {RESULTS_CSV}")


def load_existing_rows():
    """Return OrderedDict keyed by (model, str(reuse)) of rows already in the CSV."""
    from collections import OrderedDict
    import csv
    out = OrderedDict()
    if not os.path.exists(RESULTS_CSV):
        return out
    try:
        with open(RESULTS_CSV, newline="") as f:
            for r in csv.DictReader(f):
                out[(r.get("model"), str(r.get("reuse")))] = dict(r)
    except Exception:
        pass
    return out


def _already_done(row, stage):
    """A config counts as done if it succeeded AND produced this stage's output."""
    if str(row.get("status")) != "ok":
        return False
    if stage >= 1:
        return bool(row.get("hls_cycles"))     # csynth metrics present
    return bool(row.get("project_written"))    # stage 0 codegen present


def _save_csv(rows):
    import csv
    keys = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    with open(RESULTS_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stage", type=int, choices=[0, 1, 2], default=0,
                    help="0=convert+numeric, 1=+csynth, 2=+bitstream (default 0)")
    ap.add_argument("--models", nargs="*", default=None,
                    help="model basenames; default = 5 Pareto candidates")
    ap.add_argument("--reuse", nargs="*", type=int, default=None,
                    help="reuse factors; default 1 2 4 8")
    ap.add_argument("--n-check", type=int, default=2000,
                    help="num test beats for stage-0 numeric comparison")
    args = ap.parse_args()

    models = args.models or DEFAULT_MODELS
    if not models or models == ["auto"]:
        models = sorted(os.path.basename(p)[:-3]
                        for p in glob.glob(os.path.join(MODELS_DIR, "*.h5"))
                        if not p.endswith(".weights.h5"))
    reuse = args.reuse or DEFAULT_REUSE
    run(args.stage, models, reuse, args.n_check)


if __name__ == "__main__":
    main()
