# Step 4 — QKeras ↔ HLS C-simulation equivalence

Functional verification that the generated HLS C++ inference matches the QKeras
model it is derived from (paper Sec VII, future-work item "functional
equivalence"). Run on Windows via MinGW host-compile of the hls4ml bridge
(`fpga/verify_csim.py`), comparing `hls_model.predict()` vs `qmodel.predict()`
on 500 random inputs per model.

## Critical finding: default precision overflowed

The original default `ap_fixed<16,6>` **overflowed the accumulators** → HLS did
NOT match QKeras (argmax agreement 0–52 %). Diagnosed with
`fpga/diag_precision.py` + `fpga/find_precision.py`:

| default precision | x3.0 | x1.0 | x0.25 |
|---|---|---|---|
| ap_fixed<16,6> | 2.3 | 0.0 | 0.0 |
| ap_fixed<20,8> | 4.7 | 3.7 | 100 |
| **ap_fixed<22,10>** | **100** | **100** | **100** ← minimal correct |
| ap_fixed<24,10>+ | 100 | 100 | 100 |

Root cause = too few **integer** bits in the accumulator fallback (10 int bits
suffice even at 3× input overdrive on the worst-case model c6_c6_d8). Fix:
`DEFAULT_PRECISION = ap_fixed<24,10>` in `hls4ml_zcu102.py` (2-bit margin).

**Consequence:** the first stage-1 sweep (archived as
`hardware_results_OVERFLOW_invalid.csv`) is numerically invalid and was
re-run with the corrected precision.

## Equivalence after fix (ap_fixed<24,10>)

| model | argmax agree % | max |Δlogit| | mean |Δlogit| |
|---|---|---|---|
| qkeras_c6_c6_d8_o8_a6 | 100.00 | 0.0244 | 0.00029 |
| qkeras_c6_c6_d4_o8_a6 | 100.00 | 0.0342 | 0.00037 |
| qkeras_c8_c4_d6_o8_a4 | 100.00 | 0.1055 | 0.00012 |
| qkeras_c6_c4_d4_o8_a6 | 100.00 | 0.0508 | 0.00049 |
| qkeras_c4_c4_d4_o8_a6 | 100.00 | 0.0293 | 0.00012 |

All 5 Pareto models reproduce the QKeras argmax exactly; residual logit
differences (~1e-4 mean) are fixed-point rounding. Functional equivalence
established.
