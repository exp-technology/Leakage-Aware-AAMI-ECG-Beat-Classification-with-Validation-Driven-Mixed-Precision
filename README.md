# Leakage-Aware AAMI ECG Beat Classification — Validation-Driven Mixed-Precision for FPGA Edge Inference

Reproducible **hardware-aware methodology** for selecting mixed-precision ECG
heartbeat classifiers (AAMI N/S/V/F) for FPGA deployment, under a leakage-aware
patient-independent evaluation protocol. This repository contains the
**software-stage** (QKeras mixed-precision search + Pareto screening) and the
**hardware-stage** (hls4ml synthesis, implementation, power/energy, and
functional verification) targeting the **AMD Kria KV260 (XCK26)**.

> Software-stage precision selection uses **training/validation only**; the
> held-out **DS2 test set** is reserved for final locked-model evaluation.

## Highlights

- **5 Pareto QKeras candidates** (4/6/8-bit) screened from 81 configurations.
- **QKeras ↔ HLS functional equivalence: 100 %** (after fixing an accumulator
  precision overflow, caught by C-simulation).
- **Full hls4ml reuse-factor sweep** on the real KV260 part (no proxy): 20/20 meet
  a 5 ns (200 MHz) timing target; 19/20 fit the device.
- **Post-implementation power + energy**: down to **~5–6 µJ / inference**.
- **Quantization cost vs float baseline: only 0.013 macro-F1** on the test set.
- Side-by-side **KV260 vs ZCU102** comparison.

See **[`fpga/FINAL_REPORT.md`](fpga/FINAL_REPORT.md)** for the full results,
analysis, comparison, and mapping to the paper sections.

## Repository layout

```
Ecg_fpga.ipynb                      # software stage: training + mixed-precision search
run5_top5_pareto_full_train/        # the 5 Pareto QKeras models (.h5/.weights/config) + summary
fpga/                               # hardware stage (this work)
  ├─ FINAL_REPORT.md                # ★ complete final report (data, analysis, comparison)
  ├─ RESULTS_SUMMARY.md             # narrative summary
  ├─ TOOLCHAIN.md                   # toolchain + reproducibility record
  ├─ csim_equivalence.md            # QKeras↔HLS equivalence + precision fix
  ├─ paper_tables.{md,tex}          # paper-ready tables
  ├─ *.csv                          # hardware / power / test-set / float-baseline results
  ├─ figs/                          # hardware Pareto plots
  └─ *.py / *.bat / *.ps1 / *.tcl   # the reproducible pipeline (see below)
```

## Pipeline (hardware stage)

| Script | Purpose |
|---|---|
| `load_pareto_model.py` | rebuild Keras-3/qkeras-v3 models in qkeras-0.9 + transfer weights (hls4ml-compatible) |
| `hls4ml_zcu102.py` + `run_synth.bat`/`run_sweep.bat` | convert + C-synthesis reuse sweep |
| `verify_csim.py`, `diag_precision.py`, `find_precision.py` | QKeras↔HLS equivalence + precision tuning |
| `analyze_results.py` | utilization %, hardware Pareto, fit check, plots |
| `eval_testset.py` | held-out DS2 test-set metrics |
| `train_float_baseline.py` | non-quantized float baseline |
| `impl_power.tcl` + `step5_power.py` | Vivado implementation → power → energy |
| `make_paper_tables.py` | assemble paper tables |
| `gen_accel_project.py` + `run_bitstream.bat` | KV260 VivadoAccelerator bitstream flow (Tahap 2) |

## Environment

```bash
conda create -n ecg-fpga python=3.10 -y
conda activate ecg-fpga
pip install "tensorflow==2.15.1" "keras==2.15.0" "numpy<2"
pip install "qkeras==0.9.0" hls4ml scikit-learn pandas matplotlib
# HLS/impl: AMD Vitis HLS + Vivado 2026.1 (KV260/XCK26 is free-license covered)
```
Verified versions in `fpga/requirements_hls4ml_vivado2026.txt`.

## Not included (see `.gitignore`)

Raw/preprocessed datasets (MIT-BIH is public), build artifacts, the Vivado
license, and the paper PDF are intentionally excluded. The preprocessed
`X/y_{train,val,test}.npy` are produced by `Ecg_fpga.ipynb`.

## Status

Software + hardware stages (synthesis, implementation, power, verification) are
**complete on KV260**. On-board bitstream deployment + end-to-end latency
(Tahap 2) is set up and de-risked but **deferred pending physical board access**.
