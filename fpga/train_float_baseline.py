#!/usr/bin/env python3
# ============================================================
# train_float_baseline.py  (paper Future Work: "comparison with the float baseline")
#
# Trains a NON-quantized float32 version of the exact same 1D-CNN architecture
# used for the QKeras Pareto models, with the identical training recipe from the
# notebook (Adam 1e-3, SparseCategoricalCrossentropy from_logits, class-weighted,
# EarlyStopping/ReduceLROnPlateau on val_loss, 40 epochs, batch 256), then
# evaluates on the held-out DS2 TEST set with the same metrics as eval_testset.py.
#
# This quantifies the accuracy COST of quantization: float baseline vs the
# quantized Pareto models. Runs entirely in the ecg-fpga env, no Xilinx tools.
#
#   conda run -n ecg-fpga python fpga/train_float_baseline.py
# ============================================================
import os
import sys
import csv
import numpy as np
import tensorflow as tf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hls4ml_zcu102 as drv

DATA_DIR = os.environ.get("ECG_DATA_DIR", os.path.join(
    drv.REPO_ROOT, "data", "content", "data", "processed_rr_channels"))
OUT_CSV = os.path.join(drv.REPO_ROOT, "fpga", "float_baseline_results.csv")
MODEL_OUT = os.path.join(drv.REPO_ROOT, "fpga", "float_baseline.h5")

# Same architecture constants as the QKeras models (load_pareto_model.py)
CONV1, CONV2, DENSE, KSIZE, NCLASSES = 16, 32, 32, 5, 4
LR, EPOCHS, BATCH, MAX_WEIGHT = 1e-3, 40, 256, 15.0
SEED = 42


def build_float_model(input_shape=(256, 5)):
    """Identical topology to the QKeras models, but plain float32 layers."""
    inp = tf.keras.Input(shape=input_shape, name="ecg_rr_channels_input")
    x = tf.keras.layers.Conv1D(CONV1, KSIZE, padding="same", name="conv1")(inp)
    x = tf.keras.layers.ReLU(name="act1")(x)
    x = tf.keras.layers.MaxPooling1D(2, name="pool1")(x)
    x = tf.keras.layers.Conv1D(CONV2, KSIZE, padding="same", name="conv2")(x)
    x = tf.keras.layers.ReLU(name="act2")(x)
    x = tf.keras.layers.MaxPooling1D(2, name="pool2")(x)
    x = tf.keras.layers.GlobalAveragePooling1D(name="gap")(x)
    x = tf.keras.layers.Dense(DENSE, name="dense1")(x)
    x = tf.keras.layers.ReLU(name="act_dense")(x)
    out = tf.keras.layers.Dense(NCLASSES, name="output")(x)   # logits
    return tf.keras.Model(inp, out, name="float_baseline")


def load(split):
    X = np.load(os.path.join(DATA_DIR, f"X_{split}.npy")).astype(np.float32)
    y = np.load(os.path.join(DATA_DIR, f"y_{split}.npy")).astype(int)
    return X, y


def main():
    from sklearn.utils.class_weight import compute_class_weight
    from sklearn.metrics import (accuracy_score, balanced_accuracy_score,
                                 f1_score, confusion_matrix)
    tf.random.set_seed(SEED)
    np.random.seed(SEED)

    Xtr, ytr = load("train")
    Xva, yva = load("val")
    Xte, yte = load("test")
    cn = [str(c) for c in np.load(os.path.join(DATA_DIR, "class_names.npy"),
                                  allow_pickle=True)]
    print(f"train={Xtr.shape} val={Xva.shape} test={Xte.shape} classes={cn}")

    w = compute_class_weight("balanced", classes=np.arange(NCLASSES), y=ytr)
    cw = {i: float(min(w[i], MAX_WEIGHT)) for i in range(NCLASSES)}
    print("class_weight:", {cn[i]: round(cw[i], 3) for i in range(NCLASSES)})

    model = build_float_model()
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=LR),
        loss=tf.keras.losses.SparseCategoricalCrossentropy(from_logits=True),
        metrics=["accuracy"])
    print(f"float params: {model.count_params()}")

    cbs = [
        tf.keras.callbacks.EarlyStopping(monitor="val_loss", patience=6,
                                         restore_best_weights=True, verbose=1),
        tf.keras.callbacks.ReduceLROnPlateau(monitor="val_loss", factor=0.5,
                                             patience=3, min_lr=1e-5, verbose=1),
    ]
    model.fit(Xtr, ytr, validation_data=(Xva, yva), epochs=EPOCHS,
              batch_size=BATCH, class_weight=cw, callbacks=cbs, verbose=2)
    model.save(MODEL_OUT)
    print(f"saved -> {MODEL_OUT}")

    def metrics(X, y):
        yp = np.argmax(model.predict(X, batch_size=1024, verbose=0), axis=1)
        f1c = f1_score(y, yp, average=None, labels=list(range(NCLASSES)),
                       zero_division=0)
        return {
            "acc": round(accuracy_score(y, yp), 4),
            "balanced_acc": round(balanced_accuracy_score(y, yp), 4),
            "macro_f1": round(f1_score(y, yp, average="macro", zero_division=0), 4),
            "weighted_f1": round(f1_score(y, yp, average="weighted", zero_division=0), 4),
            "per_class": {cn[i]: round(float(f1c[i]), 4) for i in range(NCLASSES)},
            "cm": confusion_matrix(y, yp, labels=list(range(NCLASSES))),
        }

    mv, mt = metrics(Xva, yva), metrics(Xte, yte)
    print(f"\n=== FLOAT BASELINE ===")
    print(f"  VAL : macroF1={mv['macro_f1']} acc={mv['acc']} balAcc={mv['balanced_acc']}")
    print(f"  TEST: macroF1={mt['macro_f1']} acc={mt['acc']} balAcc={mt['balanced_acc']}")
    print("  TEST per-class F1:", mt["per_class"])
    print("  TEST confusion (rows=true N/S/V/F):")
    for c, r in zip(cn, mt["cm"]):
        print(f"    {c}: " + " ".join(f"{v:6d}" for v in r))

    row = {"model": "float_baseline", "params": model.count_params(),
           "val_macro_f1": mv["macro_f1"], "val_acc": mv["acc"],
           "test_macro_f1": mt["macro_f1"], "test_acc": mt["acc"],
           "test_balanced_acc": mt["balanced_acc"],
           "test_weighted_f1": mt["weighted_f1"]}
    for c in cn:
        row[f"test_f1_{c}"] = mt["per_class"][c]
    with open(OUT_CSV, "w", newline="") as f:
        w2 = csv.DictWriter(f, fieldnames=list(row))
        w2.writeheader()
        w2.writerow(row)
    print(f"\nSaved -> {OUT_CSV}")
    print("\nCompare test_macro_f1 vs quantized models in test_set_results.csv "
          "to quantify the quantization accuracy cost.")


if __name__ == "__main__":
    main()
