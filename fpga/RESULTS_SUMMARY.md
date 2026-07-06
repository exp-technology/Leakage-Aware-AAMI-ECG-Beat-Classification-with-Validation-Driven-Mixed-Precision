# AAMI-Pareto-ECG-FPGA — hardware-stage results (target: AMD Kria KV260)

Target device **XCK26** (`xck26-sfvc784-2LV-c`, KV260), synthesized **and
implemented directly on the real target** — covered by the free Vivado BASIC
license, so **no proxy** (ZU9/ZCU102 is not license-covered). Precision
`ap_fixed<24,10>`; hls4ml 1.3.0 + Vitis HLS 2026.1; `io_stream`, `Resource`,
5 ns target. KV260 fabric totals: LUT 117 120, FF 234 240, DSP 1 248,
BRAM18K 288. (ZCU102/proxy runs archived as `*_ZCU102proxy.csv`.)

## Step 4 — functional equivalence (QKeras ↔ HLS)
All 5 models: **100 % argmax agreement** with QKeras (mean |Δlogit| ~1e-4). The
default `ap_fixed<16,6>` overflowed (0–52 %); fixed to `<24,10>` (see
`csim_equivalence.md`). QKeras test metrics below are therefore the on-hardware
accuracy.

## Step 11 — held-out TEST set (DS2, 47 527 beats; part-independent)

| model | val F1 | test F1 | test acc | F1 N/S/V/F |
|---|---|---|---|---|
| c6_c6_d8 | 0.691 | 0.513 | 0.813 | 0.89/0.36/0.80/0.00 |
| c6_c6_d4 | **0.696** | 0.567 | 0.859 | 0.92/0.58/0.77/0.00 |
| c8_c4_d6 | 0.694 | **0.585** | 0.872 | 0.93/0.60/0.81/0.00 |
| c6_c4_d4 | 0.691 | 0.560 | 0.910 | 0.96/0.53/0.75/0.00 |
| c4_c4_d4 | 0.664 | 0.544 | 0.900 | 0.95/0.48/0.74/0.00 |
| **float baseline** | 0.624 | **0.598** | 0.893 | 0.94/0.61/0.84/0.00 |

- Large validation→test gap (~0.13–0.18) — supports the leakage-aware argument.
- **Quantization cost tiny**: best quantized (c8_c4_d6, 0.585) is only 0.013
  macro-F1 below float (0.598).
- **Class F collapses in float too** (F1≈0) → data-inherent limit, not quantization.

## Step 2/3/6/7/9 — hardware sweep on KV260 (20/20, all meet 5 ns timing)

Utilization vs KV260 (much tighter than ZCU102). **`c6_c6_d8 @ rf1` does NOT fit
KV260 (LUT 111.6 %)** — the only infeasible config; all others fit. Full table:
`hardware_results_enriched.csv` (`fits` column); paper table `paper_tables.md` T2.

Representative fit/latency/util:
| config | Lat µs | LUT% | DSP% | BRAM% | fits |
|---|---|---|---|---|---|
| c6_c6_d8 rf1 | 19.5 | 111.6 | 21.2 | 39.9 | **NO** |
| c6_c6_d4 rf1 | 18.2 | 92.0 | 3.9 | 39.9 | yes (tight) |
| c8_c4_d6 rf1 | 20.8 | 83.3 | 11.7 | 34.0 | yes |
| c6_c6_d4 rf25 | 50.6 | 22.7 | 9.3 | 50.4 | yes |
| c8_c4_d6 rf25 | 50.6 | 21.0 | 9.3 | 43.1 | yes |

**New KV260 finding:** on the smaller KV260, reuse factor governs *feasibility*
(not just the latency/resource trade-off) — some parallel configs are infeasible,
so hardware-stage refinement (beyond the software Pareto) is essential.

## Step 5/8 — post-implementation power + energy on KV260

Vectorless power after synth+place+route; Energy = P_dyn × Latency_core (eq 40).

| candidate | Lat µs | dyn W | total W | **energy µJ** |
|---|---|---|---|---|
| c4_c4_d4 rf1 | 16.9 | 0.306 | 0.595 | **5.18** |
| c6_c6_d4 rf1 | 18.2 | 0.331 | 0.621 | **6.03** |
| c8_c4_d6 rf25 | 50.6 | 0.305 | 0.595 | 15.43 |
| c6_c6_d4 rf25 | 50.6 | 0.438 | 0.729 | 22.16 |

KV260 is more energy-efficient than the ZCU102/proxy (lower static power on the
smaller die): e.g. c6_c6_d4 rf25 energy 22.2 µJ (KV260) vs 31.8 µJ (proxy).

## Final candidate (validation + hardware, NOT test)
By validation macro-F1 the best model is **c6_c6_d4** (0.696). Two operating points:
- **c6_c6_d4 @ rf1** — 18 µs, **6.0 µJ**, but LUT 92 % (fits, little headroom).
- **c6_c6_d4 @ rf25** — 51 µs, 22 µJ, LUT 23 % (comfortable headroom).

Recommended for KV260: **c6_c6_d4 @ rf25** (comfortable fit + best val F1), or rf1
if minimum latency/energy is required and 92 % LUT is acceptable. Test macro-F1
of c6_c6_d4 = 0.567.

## Tahap 2 (KV260 bitstream) — infrastructure built, deferred
hls4ml has no KV260 board, so a custom one was added (supported_boards.json +
`templates/vivado_accelerator/kv260`) with driver scripts `gen_accel_project.py`
+ `run_bitstream.bat`. Verified working: HLS synth + AXI IP export, block design
(PS+DMA+accelerator) assemble, make_wrapper. Six Windows/Vitis-2026.1 hurdles
cleared (missing vivado_hls, os.rename, AXI double-read, .bat `call`, IP versions,
260-char MAX_PATH → build under `C:\kv\accel`). Not finished: final bitstream P&R
+ on-board end-to-end latency (eq 41) — needs a physical KV260 + PYNQ SD image.
Resume when the board is available.

## Optional (license-free)
- RR-channel ablation (1-ch vs 5-ch); multi-seed confidence intervals.
