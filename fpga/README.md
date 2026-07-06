# FPGA hardware-stage refinement (hls4ml → ZCU102)

This folder takes the 5 software-stage Pareto QKeras candidates in
`../run5_top5_pareto_full_train/models/` and pushes them through hls4ml to
the Xilinx **ZCU102** board, sweeping `ReuseFactor ∈ {1,2,4,8}` — i.e. the
hardware stage described in Section 7 (CAPS Stage 2) of the paper.

## What the script does

`hls4ml_zcu102.py` runs in three stages (`--stage`):

| Stage | Adds | Needs Xilinx tools? | Output |
|-------|------|---------------------|--------|
| **0** | convert + compile + numeric check (hls C-sim vs QKeras) | **No** | agreement %, acc, macro-F1 |
| **1** | + C-synthesis (`csynth`) | Yes (Vitis/Vivado HLS) | cycles, core latency, LUT/FF/BRAM/DSP |
| **2** | + Vivado logic synth + **bitstream** + PYNQ driver | Yes (full Vivado) | `.bit` + `.hwh` for the board |

Results from every `(model, reuse)` pair are appended to
`fpga/hardware_results.csv`.

## The model-format gotcha (important)

The 5 Pareto `.h5` files were trained with **Keras 3.13 + qkeras-v3** (layers
serialized as `qkeras>QConv1D`). hls4ml 1.3's `keras_v3` frontend has **no
qkeras-v3 handler** — only the **Keras-2 / qkeras-0.9** frontend parses QKeras
reliably. So we do **not** load the `.h5` directly. Instead
[`load_pareto_model.py`](load_pareto_model.py):

1. rebuilds the identical architecture in qkeras-0.9 from `<name>_config.json`, and
2. copies the float master weights out of `<name>.weights.h5`
   (`layers/<layer>/vars/0` = kernel, `vars/1` = bias).

Weights are backend-agnostic float32 and the quantizers are reconstructed with
the same params, so the rebuilt model is numerically equivalent — and now in a
form hls4ml can synthesize. The main script uses this loader automatically.

## Prerequisites

**Conda env (already built as `ecg-fpga`):**
```bash
conda create -n ecg-fpga python=3.10 -y
conda activate ecg-fpga
pip install "tensorflow==2.15.1" "keras==2.15.0" "numpy<2"
pip install "qkeras==0.9.0" hls4ml scikit-learn pandas matplotlib
```
Verified versions: tensorflow 2.15.1, keras 2.15.0, numpy 1.26.4,
qkeras 0.9.0, hls4ml 1.3.0.

Run stage 0 (conversion + codegen, no Xilinx tools, no compiler needed):
```bash
python fpga/hls4ml_zcu102.py --stage 0           # all 5 models, writes HLS projects
```

**Optional numeric check (hls C-sim vs QKeras).** Needs (a) the preprocessed
test arrays from Colab and (b) a C++ compiler for hls4ml's `compile()`
(`g++`/MSVC — not present on stock Windows; install e.g. `conda install
m2w64-toolchain`, or run this step in WSL2):
```bash
export ECG_DATA_DIR=/path/to/processed_rr_channels   # X_test.npy, y_test.npy, class_names.npy
python fpga/hls4ml_zcu102.py --stage 0
```
Without a compiler the numeric comparison is skipped gracefully; conversion +
codegen still prove the model is hls4ml-compatible.

### Stage 1 — C-synthesis on Windows with Vitis 2026.1 (VERIFIED)

hls4ml 1.3.0 csynth **works with Vitis HLS 2026.1**. Use the wrapper
[`run_synth.bat`](run_synth.bat) — it sources Vitis `settings64.bat` then runs
the driver in the ecg-fpga env:
```bat
fpga\run_synth.bat --stage 1 --reuse 1 5 25 100
fpga\run_synth.bat --stage 1 --models qkeras_c4_c4_d4_o8_a6 --reuse 1
```
Override `VITIS_SETTINGS` / `ECG_PY` in the .bat if your install differs
(default `C:\AMDDesignTools\2026.1\Vitis\settings64.bat`).

Four Windows blockers we already cleared (see comments in the scripts):

1. **Smart App Control** blocked `vitis-run.exe` (mislabeled "organization
   Device Guard" — it's a personal-PC feature). Turn SAC **off** in Windows
   Security (irreversible).
2. **OneDrive** locks files → `PermissionError` on the HLS build dir. Build
   dirs now default to `~/hls_ecg_projects` (`ECG_HLS_OUT`), OUTSIDE OneDrive.
3. **ZCU102 part `xczu9eg-ffvb1156-2-e` not installed** in this Vitis (only
   xczu1–7 of zynquplus). HLS resource/latency numbers are family+speed-grade
   determined, so synth against a same-grade installed proxy:
   `set ECG_PART=xczu7ev-ffvc1156-2-e`. The real part is still needed for
   utilization % and the stage-2 bitstream → add it via the AMD installer.
4. Non-fatal `config_array_partition: Unknown option '-maximum_size'` (removed
   in 2026.1) — synthesis completes fine.

First verified result (`c4_c4_d4_o8_a6` @ reuse=1, xczu7ev, 5 ns):
cycles 3384 → 16.92 µs, Fmax 274 MHz, LUT 62063, FF 16180, BRAM_18K 101, DSP 33.

> **ReuseFactor:** hls4ml clamps RF to per-layer divisors. conv1 accepts
> `{1,5,25,50,100,200,400}`, so the paper's `{1,2,4,8}` get clamped — the
> default sweep is `{1,5,25,100}` (parallel→serial).

### Stage 2 — bitstream for the board

Per `(model, reuse)` takes **30–90 min** (logic synth + place&route) and needs
the real `xczu9eg` part installed. The `VivadoAccelerator` backend targets
`board=zcu102`; if its automation breaks on 2026.1, export the hls4ml IP and
build the Vivado block design manually.
```bat
fpga\run_synth.bat --stage 2 --models qkeras_c4_c4_d4_o8_a6 --reuse 1
```

## Known risk: `GlobalAveragePooling1D`

The model ends with `GAP → Dense(32) → 4 logits`. GAP support in hls4ml
varies by version. If stage 0 conversion throws on the GAP layer, the
drop-in fix (numerically identical, since the temporal length after two
`MaxPool(2)` layers is 64) is to retrain/clone with:

```python
# replace  GlobalAveragePooling1D()
x = AveragePooling1D(pool_size=64)(x)   # -> shape (1, channels)
x = Flatten()(x)
```

## Deploying on the board (after stage 2)

Stage 2 emits a `.bit` + `.hwh` and an hls4ml NeuralNetworkOverlay driver.
On the ZCU102 running PYNQ:

```python
from hls4ml.model.profiling import ...   # (driver shipped in the project dir)
import numpy as np
# overlay.predict(X) returns the 4 logits; argmax on the host = N/S/V/F
```

Report **HLS core latency** (stage 1) and **end-to-end latency**
(driver + DMA + accelerator, measured on board) **separately** — this is the
transparency point the paper makes (`Latency_e2e = driver + DMA + accelerator`).

## Suggested order

1. `--stage 0` for all 5 models → confirm hls-vs-QKeras agreement ≥ ~0.99.
2. `--stage 1 --reuse 1 2 4 8` → fill the latency/resource table.
3. Pick the Pareto-best on the hardware frontier, then `--stage 2` just for that one to get a bitstream.
