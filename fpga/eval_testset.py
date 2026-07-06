#!/usr/bin/env python3
# ============================================================
# eval_testset.py  (paper Step 11: final locked-model test-set evaluation)
#
# Evaluates the 5 Pareto QKeras models on the held-out DS2 TEST set (never used
# during precision selection). Because Step 4 proved the HLS C model reproduces
# QKeras exactly (fpga/csim_equivalence.md), these QKeras test metrics ARE the
# on-hardware accuracy. Reports AAMI-relevant metrics: accuracy, balanced
# accuracy, macro-F1, weighted-F1, and per-class N/S/V/F F1 + confusion matrix.
#
#   conda run -n ecg-fpga python fpga/eval_testset.py
# ============================================================
import os
import sys
import csv
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hls4ml_zcu102 as drv

DATA_DIR = os.environ.get("ECG_DATA_DIR", os.path.join(
    drv.REPO_ROOT, "data", "content", "data", "processed_rr_channels"))
OUT_CSV = os.path.join(drv.REPO_ROOT, "fpga", "test_set_results.csv")
FIG_DIR = os.path.join(drv.REPO_ROOT, "fpga", "figs")
MODELS = drv.DEFAULT_MODELS


def load_data():
    X = np.load(os.path.join(DATA_DIR, "X_test.npy")).astype(np.float32)
    y = np.load(os.path.join(DATA_DIR, "y_test.npy")).astype(int)
    cn = [str(c) for c in np.load(os.path.join(DATA_DIR, "class_names.npy"),
                                  allow_pickle=True)]
    return X, y, cn


def main():
    from sklearn.metrics import (accuracy_score, balanced_accuracy_score,
                                 f1_score, confusion_matrix,
                                 classification_report)
    _, _, load_pareto_model = drv._imports()
    X, y, cn = load_data()
    print(f"TEST set: X={X.shape}  classes={cn}  N={len(y)}\n")

    rows = []
    for mname in MODELS:
        qmodel = drv.load_qkeras_model(mname, load_pareto_model)
        yp = np.argmax(qmodel.predict(X, verbose=0), axis=1)
        f1c = f1_score(y, yp, average=None, labels=list(range(len(cn))),
                       zero_division=0)
        row = {
            "model": mname,
            "test_acc": round(accuracy_score(y, yp), 4),
            "test_balanced_acc": round(balanced_accuracy_score(y, yp), 4),
            "test_macro_f1": round(f1_score(y, yp, average="macro",
                                            zero_division=0), 4),
            "test_weighted_f1": round(f1_score(y, yp, average="weighted",
                                               zero_division=0), 4),
        }
        for i, c in enumerate(cn):
            row[f"f1_{c}"] = round(float(f1c[i]), 4)
        rows.append(row)

        print(f"=== {mname} ===")
        print(f"  acc={row['test_acc']}  bal_acc={row['test_balanced_acc']}  "
              f"macroF1={row['test_macro_f1']}  weightedF1={row['test_weighted_f1']}")
        print("  per-class F1: " +
              ", ".join(f"{c}={row['f1_'+c]}" for c in cn))
        print("  confusion (rows=true N/S/V/F):")
        cm = confusion_matrix(y, yp, labels=list(range(len(cn))))
        for c, r in zip(cn, cm):
            print(f"    {c}: " + " ".join(f"{v:6d}" for v in r))
        print()

    cols = (["model", "test_acc", "test_balanced_acc", "test_macro_f1",
             "test_weighted_f1"] + [f"f1_{c}" for c in cn])
    with open(OUT_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    print(f"Saved -> {OUT_CSV}")
    print("\nNote: a non-quantized float baseline model is NOT in the repo; the "
          "val->test gap and float comparison need that baseline to be trained.")


if __name__ == "__main__":
    main()
