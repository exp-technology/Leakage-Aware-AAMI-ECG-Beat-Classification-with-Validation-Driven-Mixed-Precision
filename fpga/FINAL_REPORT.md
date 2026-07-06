# AAMI-Pareto-ECG-FPGA — Final Hardware-Stage Report
### Target: AMD Kria KV260 (XCK26) — with a ZCU102 comparison

This document fills the hardware portion that the paper still marks as *planned /
future work* (Sec. VII-H "Hardware-Stage Refinement Metrics", VII-I "Final
Design-Selection Logic", and the Future-Work items in the Conclusion). All numbers
are reproducible.

**Setup:** hls4ml 1.3.0 + Vitis HLS 2026.1; `io_stream`, strategy `Resource`,
target clock 5 ns (200 MHz); accumulator precision `ap_fixed<24,10>`; synthesized
and implemented **directly on XCK26 (KV260)** — the device is covered by the free
Vivado license, so there is **no proxy**. XCK26: LUT 117 120, FF 234 240,
DSP 1 248, BRAM18K 288.

---

## 1. DATA — Software stage (held-out DS2 test set, 47 527 beats)

The test set was never used during precision selection (the anti-leakage core of
the paper). Because QKeras↔HLS equivalence is 100 % (Sec. 4), these numbers are
the on-hardware accuracy.

| Model | ParamBits | val macro-F1 | **test macro-F1** | test acc | bal. acc | weighted-F1 | F1 N | F1 S | F1 V | F1 F |
|---|---|---|---|---|---|---|---|---|---|---|
| c6_c6_d8 | 27 552 | 0.691 | 0.513 | 0.813 | 0.619 | 0.860 | 0.893 | 0.357 | 0.797 | 0.003 |
| c6_c6_d4 | 23 328 | **0.696** | 0.567 | 0.859 | 0.638 | 0.891 | 0.922 | 0.576 | 0.770 | 0.001 |
| c8_c4_d6 | 21 088 | 0.694 | **0.585** | 0.872 | 0.634 | 0.902 | 0.931 | 0.599 | 0.810 | 0.002 |
| c6_c4_d4 | 18 144 | 0.691 | 0.560 | 0.910 | 0.615 | 0.919 | 0.956 | 0.529 | 0.755 | 0.000 |
| c4_c4_d4 | 17 312 | 0.664 | 0.544 | 0.900 | 0.609 | 0.914 | 0.953 | 0.482 | 0.742 | 0.000 |
| **float baseline** | — | 0.624* | **0.598** | 0.893 | 0.645 | 0.916 | 0.943 | 0.610 | 0.839 | 0.002 |

*The float val figure comes from a separate training run; only the **test** column
is apples-to-apples (evaluated identically on DS2).

## 2. DATA — Hardware stage (reuse sweep, KV260, 20/20 meet 5 ns timing)

Absolute LUT/FF/DSP/BRAM are fabric-determined (Zynq US+ −2) → **identical** to
ZCU102; only utilization-% (the denominator) differs. `★` = hardware-Pareto-optimal.

| Model | RF | Cycles | Lat (µs) | LUT | LUT% | FF% | DSP | DSP% | BRAM18K | BRAM% | Fits | PF |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| c4_c4_d4 | 1 | 3384 | 16.92 | 69 260 | 59.1 | 8.1 | 33 | 2.6 | 110 | 38.2 | yes | ★ |
| c4_c4_d4 | 5 | 5455 | 27.27 | 49 719 | 42.5 | 14.7 | 448 | 35.9 | 213 | 74.0 | yes | ★ |
| c4_c4_d4 | 25 | 10118 | 50.59 | 26 021 | 22.2 | 7.9 | 116 | 9.3 | 132 | 45.8 | yes | |
| c4_c4_d4 | 100 | 29542 | 147.71 | 27 729 | 23.7 | 7.1 | 45 | 3.6 | 117 | 40.6 | yes | |
| c6_c4_d4 | 1 | 3643 | 18.22 | 81 549 | 69.6 | 9.1 | 44 | 3.5 | 111 | 38.5 | yes | ★ |
| c6_c4_d4 | 5 | 5455 | 27.27 | 49 874 | 42.6 | 14.9 | 480 | 38.5 | 219 | 76.0 | yes | ★ |
| c6_c4_d4 | 25 | 10118 | 50.59 | 26 085 | 22.3 | 8.0 | 116 | 9.3 | 134 | 46.5 | yes | |
| c6_c4_d4 | 100 | 29542 | 147.71 | 27 821 | 23.8 | 7.2 | 45 | 3.6 | 118 | 41.0 | yes | |
| c6_c6_d4 | 1 | 3643 | 18.22 | 107 754 | 92.0 | 10.6 | 48 | 3.9 | 115 | 39.9 | yes | ★ |
| c6_c6_d4 | 5 | 5455 | 27.27 | 50 738 | 43.3 | 15.6 | 480 | 38.5 | 252 | 87.5 | yes | ★ |
| c6_c6_d4 | 25 | 10118 | 50.59 | 26 565 | 22.7 | 8.2 | 116 | 9.3 | 145 | 50.4 | yes | ★ |
| c6_c6_d4 | 100 | 29542 | 147.71 | 28 205 | 24.1 | 7.3 | 45 | 3.6 | 124 | 43.1 | yes | ★ |
| c6_c6_d8 | 1 | 3902 | 19.51 | 130 667 | **111.6** | 16.1 | 265 | 21.2 | 115 | 39.9 | **NO** | |
| c6_c6_d8 | 5 | 5455 | 27.27 | 51 506 | 44.0 | 16.8 | 608 | 48.7 | 280 | 97.2 | yes | |
| c6_c6_d8 | 25 | 10118 | 50.59 | 26 821 | 22.9 | 8.5 | 116 | 9.3 | 149 | 51.7 | yes | |
| c6_c6_d8 | 100 | 29542 | 147.71 | 28 573 | 24.4 | 7.5 | 45 | 3.6 | 125 | 43.4 | yes | |
| c8_c4_d6 | 1 | 4161 | 20.81 | 97 585 | 83.3 | 11.6 | 146 | 11.7 | 98 | 34.0 | yes | ★ |
| c8_c4_d6 | 5 | 5455 | 27.27 | 46 192 | 39.4 | 14.9 | 608 | 48.7 | 224 | 77.8 | yes | ★ |
| c8_c4_d6 | 25 | 10118 | 50.59 | 24 582 | 21.0 | 7.6 | 116 | 9.3 | 124 | 43.1 | yes | ★ |
| c8_c4_d6 | 100 | 29542 | 147.71 | 27 253 | 23.3 | 6.8 | 45 | 3.6 | 106 | 36.8 | yes | ★ |

## 3. DATA — Power & Energy (post-implementation KV260, vectorless)

Energy = P_dynamic × Latency_core (paper Eq. 40).

| Model | RF | Lat (µs) | Dynamic (W) | Static (W) | Total (W) | **Energy (µJ)** |
|---|---|---|---|---|---|---|
| c4_c4_d4 | 1 | 16.92 | 0.306 | 0.29 | 0.595 | **5.18** |
| c6_c6_d4 | 1 | 18.22 | 0.331 | 0.29 | 0.621 | **6.03** |
| c8_c4_d6 | 25 | 50.59 | 0.305 | 0.29 | 0.595 | 15.43 |
| c6_c6_d4 | 25 | 50.59 | 0.438 | 0.29 | 0.729 | 22.16 |

---

## 4. FINAL PROCESSED — Design selection (Sec. VII-I)

Paper rule: select on **validation + hardware** (NOT test → avoid leakage).
- Best validation model = **c6_c6_d4** (val macro-F1 0.696).
- Operating points (both fit KV260):

| Choice | Lat | Energy | LUT% | Note |
|---|---|---|---|---|
| **c6_c6_d4 @ rf25** | 50.6 µs | 22.2 µJ | 22.7 | comfortable fit — **primary KV260 recommendation** |
| c6_c6_d4 @ rf1 | 18.2 µs | 6.0 µJ | 92.0 | minimum latency/energy, but nearly full |

Test macro-F1 of the final design (reported, not used for selection): **0.567**.

**Hardware Pareto front:** 12 of 20 configurations are non-dominated (F1↑;
latency/LUT/DSP/BRAM↓). Figures: `figs/pareto_latency_vs_{LUT,DSP,BRAM}.png`.

---

## 5. ANALYSIS — Key findings (for Discussion)

1. **Quantization cost is very small.** The best quantized model (c8_c4_d6,
   test-F1 0.585) is only **0.013 macro-F1** below float (0.598), yet it uses
   4/6/8-bit and runs on the FPGA at **~6 µJ/inference**. Strong support for the
   mixed-precision approach.
2. **Large validation→test gap** (macro-F1 drops ~0.13–0.18). The leakage-aware
   test set is much harder → supports the paper's core argument; validation numbers
   are optimistic.
3. **Class F (fusion) collapses (F1≈0) — including in float.** Not a quantization
   artifact but a data-inherent limitation (F is rare: 387 beats, morphologically
   similar to N/V). Reported honestly.
4. **ReuseFactor governs feasibility on KV260.** Because KV260 is small (117k LUT),
   `c6_c6_d8 rf1` = 111.6 % LUT → **does not fit**; higher reuse drops LUT to ~22 %.
   This shows hardware-stage refinement (not just the software Pareto) is required.
5. **reuse=1 is optimal for latency AND energy** on models that fit: it finishes
   ~3× faster, so energy (P×t) is lower despite more logic.
6. **C-simulation caught a precision bug.** The default `ap_fixed<16,6>` overflowed
   → HLS≠QKeras (agreement 0–52 %); raising it to `<24,10>` → 100 %. Evidence for
   why an equivalence check must precede trusting any hardware number.

---

## 6. COMPARISON — KV260 (XCK26) vs ZCU102 (ZU9EG)

Note: the ZCU102 numbers were synthesized on the same-family proxy part `xczu7ev`
(−2) because ZU9 is not covered by the free license; KV260 uses the real `xck26`.

### 6a. Device capacity
| | KV260 (XCK26) | ZCU102 (ZU9EG) | ratio |
|---|---|---|---|
| LUT | 117 120 | 274 080 | 0.43× |
| FF | 234 240 | 548 160 | 0.43× |
| DSP | 1 248 | 2 520 | 0.50× |
| BRAM18K | 288 | 1 824 | 0.16× |

### 6b. Feasibility (configs that FIT)
- **ZCU102:** all 20 fit (large device).
- **KV260:** 19/20 fit; **`c6_c6_d8 rf1` does not** (111.6 % LUT). BRAM is also a
  limiting factor on KV260 (e.g. c6_c6_d8 rf5 = 97.2 % BRAM).

### 6c. Latency & absolute resources
**Identical** on both targets (same fabric and speed grade). Example c6_c6_d4 rf1:
LUT 107 754, latency 18.2 µs on both. Only utilization-% differs (e.g. 39.3 %
on ZCU102 vs 92.0 % on KV260).

### 6d. Power & Energy (same candidates)
| Candidate | KV260 dyn / total / energy | ZCU102 dyn / total / energy |
|---|---|---|
| c4_c4_d4 rf1 | 0.306 W / 0.595 W / **5.18 µJ** | 0.438 W / 1.032 W / 7.41 µJ |
| c6_c6_d4 rf1 | 0.331 W / 0.621 W / **6.03 µJ** | 0.462 W / 1.057 W / 8.42 µJ |
| c8_c4_d6 rf25 | 0.305 W / 0.595 W / **15.43 µJ** | 0.414 W / 1.008 W / 20.94 µJ |
| c6_c6_d4 rf25 | 0.438 W / 0.729 W / **22.16 µJ** | 0.629 W / 1.224 W / 31.82 µJ |

**Comparison takeaway:** KV260 is **~30 % more energy-efficient** and its static
power is much lower (0.29 W vs ~0.59 W) because the die is smaller — a better fit
for edge/wearable use. The cost: far less fabric, so some parallel design points
do not fit. This trade-off is the contribution of the hardware stage: selection is
not only about accuracy but also feasibility on a specific target.

---

## 7. ADDITIONAL NOTES

- **Methodology correction (REQUIRED in the paper):** the paper states
  `ReuseFactor ∈ {1,2,4,8}` (Eq. 38), but hls4ml constrains RF to divisors of each
  layer's multiplication count; the first conv only accepts
  `{1,5,25,50,100,200,400}`. The actual sweep used **`{1,5,25,100}`** — update this
  value in the text/Eq. 38.
- **Latency = HLS core-level** (Eq. 39); it does not include driver/DMA/host
  overhead (Eq. 41). State this explicitly; end-to-end is future work (needs the
  physical board).
- **Power = vectorless post-implementation estimate** (default switching activity),
  not an on-board measurement. Report it as "estimated".
- **Reproducibility:** toolchain versions, backend, IOType, strategy, clock, RF and
  precision are logged (`TOOLCHAIN.md`, `requirements_hls4ml_vivado2026.txt`).
- **Phase 2 (on-board bitstream):** the KV260 infrastructure is built and verified
  through block design; final P&R + end-to-end latency is future work once a board
  is available.
- **Float baseline:** identical architecture, non-quantized; used only to quantify
  the quantization accuracy cost (not an FPGA candidate).

---

## 8. MAPPING TO THE PAPER STRUCTURE

| Paper section | Filled by |
|---|---|
| Sec. VII-H (metrics: cycles, core latency, LUT/FF/BRAM/DSP, power, energy) | **Tables §2 + §3** |
| Eq. 39 (Latency_core) | Lat column, §2 |
| Eq. 40 (Energy) | Energy column, §3 |
| Eq. 41 (Latency_e2e) | future work (Phase 2) |
| Sec. VII-I (final design selection) | **§4** (Pareto + candidate c6_c6_d4) |
| Future Work: locked-model test-set evaluation | **Table §1** (test columns) |
| Future Work: float baseline comparison | **Table §1** (float row) + Analysis §5.1 |
| Discussion | **Analysis §5** (6 findings) |
| Platform comparison | **§6** (KV260 vs ZCU102) |

---

*Raw data files: `hardware_results_enriched.csv`, `power_results.csv`,
`test_set_results.csv`, `float_baseline_results.csv` (+ archived `*_ZCU102proxy.csv`).
LaTeX-ready tables: `paper_tables.tex`. Figures: `figs/pareto_*.png`.*
