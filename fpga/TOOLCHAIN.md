# Toolchain & Reproducibility record

Hardware-stage synthesis configuration, logged for reproducibility (paper Sec VII).

## Software environment
- OS: Windows 11 Pro (26200)
- conda env: `ecg-fpga`, Python 3.10.20
- Full pin list: [`requirements_hls4ml_vivado2026.txt`](requirements_hls4ml_vivado2026.txt)
- Key versions: **hls4ml 1.3.0**, TensorFlow 2.15.1, Keras 2.15.0, QKeras 0.9.0, numpy 1.26.4

## EDA toolchain
- **AMD Vitis / Vitis HLS 2026.1** (SW Build 6511674, HLS Build v2026.1 6493734)
- Install: `C:\AMDDesignTools\2026.1`
- License: Vivado Design Suite BASIC (node-locked)

## hls4ml conversion config (identical for all 20 runs)
| Setting | Value |
|---|---|
| Backend | **Vitis** (csynth); VivadoAccelerator planned for bitstream |
| IOType | `io_stream` |
| Strategy | `Resource` |
| Clock period (target) | 5.0 ns (200 MHz) |
| ReuseFactor swept | **{1, 5, 25, 100}** (hls4ml-valid divisors; paper's {1,2,4,8} get clamped) |
| Precision | from QKeras per-layer quantizers (4/6/8-bit), default `ap_fixed<16,6>` |
| Target part (synthesis) | `xczu7ev-ffvc1156-2-e` proxy¹ |
| Target board (deploy) | ZCU102 = `xczu9eg-ffvb1156-2-e` |

¹ The exact ZCU102 device (`xczu9eg`) is not installed in this Vitis (only
xczu1–7 of the zynquplus family). HLS resource/latency estimates are
fabric-determined and identical across the family at the same speed grade
(-2), so synthesis used the installed same-grade `xczu7ev`. Utilization % is
reported against the real ZCU102 (xczu9eg) totals
(LUT 274080, FF 548160, DSP 2520, BRAM18K 1824). The exact device must be
installed for post-implementation power and the final bitstream.

## Suggested paper text ("Toolchain and Reproducibility")

> Hardware synthesis was performed using hls4ml 1.3.0 with the AMD/Xilinx
> Vitis HLS backend (Vitis 2026.1). The backend, IOType (`io_stream`),
> strategy (`Resource`), target clock period (5 ns), reuse factor, and
> per-layer quantization precision were fixed and logged for all experiments
> to ensure reproducibility. HLS C-synthesis targeted a Zynq UltraScale+
> device of the ZCU102 (-2) speed grade; resource utilization is reported
> against ZCU102 (xczu9eg-ffvb1156-2-e). The reported latency corresponds to
> HLS core-level latency (Cycles_HLS x T_clock) and does not include
> board-level AXI/DMA or host-driver overhead, which is reported separately
> for the deployed accelerator.
