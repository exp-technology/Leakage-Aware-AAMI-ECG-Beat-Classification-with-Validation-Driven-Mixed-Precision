#!/usr/bin/env python3
# ============================================================
# load_pareto_model.py
#
# The 5 Pareto models in run5_top5_pareto_full_train/ were trained with
# Keras 3.13 + qkeras-v3 (layers serialized as `qkeras>QConv1D`, InputLayer
# config uses `batch_shape`/`optional`). hls4ml's mature, well-tested QKeras
# frontend is the Keras-2 path (qkeras 0.9). hls4ml 1.3's keras_v3 frontend
# has NO qkeras-v3 handler (only plain Keras 3 + HGQ2).
#
# So instead of loading the Keras-3 .h5 directly, we:
#   1. rebuild the IDENTICAL architecture in qkeras 0.9 (Keras 2), using the
#      per-layer bit-widths stored in <name>_config.json, and
#   2. copy the float master weights out of the Keras-3 <name>.weights.h5
#      (datasets layers/<layer>/vars/0 = kernel, vars/1 = bias) into it.
#
# The stored weights are plain float32 numpy arrays (backend-agnostic) and the
# quantizers are reconstructed with the same params (quantized_bits/relu,
# integer bits 1/1/2, alpha=1), so the rebuilt model is numerically equivalent
# to the trained one and is now in a form hls4ml can synthesize.
#
# Mirrors build_model() in notebook cell 53.
# ============================================================

import os
import json
import h5py
import numpy as np
import tensorflow as tf

from qkeras import QConv1D, QDense, QActivation
from qkeras import quantized_bits, quantized_relu

# Fixed architecture / quantizer settings (identical to the training notebook)
CONV1_FILTERS = 16
CONV2_FILTERS = 32
DENSE_UNITS   = 32
KERNEL_SIZE   = 5
WEIGHT_INTEGER_BITS = 1
BIAS_INTEGER_BITS   = 1
ACT_INTEGER_BITS    = 2

# Map: rebuilt-model layer name  ->  group name inside the Keras-3 .weights.h5
WEIGHT_NAME_MAP = {
    "qconv1":  "q_conv1d",
    "qconv2":  "q_conv1d_1",
    "qdense1": "q_dense",
    "qoutput": "q_dense_1",
}


def _qbits(bits, integer=1, alpha=1):
    return quantized_bits(bits, integer, alpha=alpha)


def build_qkeras_model(cfg, input_shape=(256, 5), num_classes=4):
    """Rebuild the exact training architecture in qkeras 0.9 (Keras 2)."""
    inp = tf.keras.Input(shape=input_shape, name="ecg_rr_channels_input")

    x = QConv1D(CONV1_FILTERS, KERNEL_SIZE, padding="same",
                kernel_quantizer=_qbits(cfg["conv1_bits"], WEIGHT_INTEGER_BITS),
                bias_quantizer=_qbits(cfg["conv1_bits"], BIAS_INTEGER_BITS),
                name="qconv1")(inp)
    x = QActivation(quantized_relu(cfg["act_bits"], ACT_INTEGER_BITS), name="qact1")(x)
    x = tf.keras.layers.MaxPooling1D(2, name="pool1")(x)

    x = QConv1D(CONV2_FILTERS, KERNEL_SIZE, padding="same",
                kernel_quantizer=_qbits(cfg["conv2_bits"], WEIGHT_INTEGER_BITS),
                bias_quantizer=_qbits(cfg["conv2_bits"], BIAS_INTEGER_BITS),
                name="qconv2")(x)
    x = QActivation(quantized_relu(cfg["act_bits"], ACT_INTEGER_BITS), name="qact2")(x)
    x = tf.keras.layers.MaxPooling1D(2, name="pool2")(x)

    x = tf.keras.layers.GlobalAveragePooling1D(name="gap")(x)

    x = QDense(DENSE_UNITS,
               kernel_quantizer=_qbits(cfg["dense_bits"], WEIGHT_INTEGER_BITS),
               bias_quantizer=_qbits(cfg["dense_bits"], BIAS_INTEGER_BITS),
               name="qdense1")(x)
    x = QActivation(quantized_relu(cfg["act_bits"], ACT_INTEGER_BITS), name="qact_dense")(x)

    out = QDense(num_classes,
                 kernel_quantizer=_qbits(cfg["output_bits"], WEIGHT_INTEGER_BITS),
                 bias_quantizer=_qbits(cfg["output_bits"], BIAS_INTEGER_BITS),
                 name="qoutput")(x)

    return tf.keras.Model(inp, out, name=cfg["name"])


def _read_keras3_weights(weights_h5):
    """Return {layer_group_name: [kernel, bias]} from a Keras-3 .weights.h5."""
    out = {}
    with h5py.File(weights_h5, "r") as f:
        layers = f["layers"]
        for gname in layers:
            vrs = layers[gname].get("vars")
            if vrs is None or "0" not in vrs:
                continue
            kernel = np.asarray(vrs["0"])
            bias = np.asarray(vrs["1"]) if "1" in vrs else None
            out[gname] = [kernel] if bias is None else [kernel, bias]
    return out


def load_pareto_model(name, models_dir):
    """Build qkeras-0.9 model `name` and load its Keras-3 trained weights."""
    cfg_path     = os.path.join(models_dir, name + "_config.json")
    weights_path = os.path.join(models_dir, name + ".weights.h5")
    if not os.path.exists(cfg_path):
        raise FileNotFoundError(cfg_path)
    if not os.path.exists(weights_path):
        raise FileNotFoundError(weights_path)

    with open(cfg_path) as f:
        cfg = json.load(f)

    model = build_qkeras_model(cfg)
    src = _read_keras3_weights(weights_path)

    for mlayer, gname in WEIGHT_NAME_MAP.items():
        if gname not in src:
            raise KeyError(f"weight group '{gname}' not found in {weights_path} "
                           f"(have: {list(src)})")
        layer = model.get_layer(mlayer)
        want = [w.shape for w in layer.get_weights()]
        got = [w.shape for w in src[gname]]
        if want != got:
            raise ValueError(f"shape mismatch for {mlayer}<-{gname}: "
                             f"model wants {want}, file has {got}")
        layer.set_weights(src[gname])

    return model, cfg


if __name__ == "__main__":
    # quick self-test
    import sys
    md = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "run5_top5_pareto_full_train", "models")
    for n in ["qkeras_c6_c6_d8_o8_a6", "qkeras_c4_c4_d4_o8_a6"]:
        m, c = load_pareto_model(n, md)
        print(f"{n}: params={m.count_params()} in={m.input_shape} out={m.output_shape}  OK")
