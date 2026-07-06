#!/usr/bin/env python3
# ============================================================
# gen_accel_project.py  (Tahap 2, step 1)
#
# Converts one candidate with the VivadoAccelerator backend + custom kv260 board
# (adds the AXI-Stream wrapper myproject_axi + DMA block design + PYNQ driver),
# and WRITES the project. It does NOT call build() — on Vitis 2026.1 hls4ml's
# VivadoAccelerator build wants the missing `vivado_hls`; instead we run the two
# generated TCLs manually (vitis-run for HLS synth+export, vivado for bitstream)
# from run_bitstream.bat.
#
#   python fpga/gen_accel_project.py qkeras_c6_c6_d4_o8_a6 25
# ============================================================
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hls4ml_zcu102 as drv

MODEL = sys.argv[1] if len(sys.argv) > 1 else "qkeras_c6_c6_d4_o8_a6"
RF = int(sys.argv[2]) if len(sys.argv) > 2 else 25
# Very SHORT output dir: Vivado + long hls4ml module names blow past Windows'
# 260-char MAX_PATH under the normal ~/hls_ecg_projects/..._kv260accel path.
OUT = os.environ.get("ECG_ACCEL_OUT", r"C:\kv\accel")


def main():
    import hls4ml, shutil
    _, _, load_pareto_model = drv._imports()
    if os.path.isdir(OUT):
        shutil.rmtree(OUT, ignore_errors=True)
    model = drv.load_qkeras_model(MODEL, load_pareto_model)

    cfg = hls4ml.utils.config_from_keras_model(
        model, granularity="name", backend="VivadoAccelerator",
        default_precision=drv.DEFAULT_PRECISION)
    cfg["Model"]["ReuseFactor"] = RF
    cfg["Model"]["Strategy"] = "Resource"
    for lay in cfg.get("LayerName", {}).values():
        lay["ReuseFactor"] = RF

    hls_model = hls4ml.converters.convert_from_keras_model(
        model, hls_config=cfg, backend="VivadoAccelerator",
        board="kv260", interface="axi_stream", io_type="io_stream",
        output_dir=OUT, clock_period=drv.CLOCK_PERIOD_NS)
    hls_model.write()

    # vitis-run runs build_prj.tcl with NO argv, so the `array set opt` defaults
    # decide the flow. Set it to HLS synth + IP export only (skip the slow/fragile
    # csim/cosim/validation) so we get the IP the block design needs.
    bp = os.path.join(OUT, "build_prj.tcl")
    txt = open(bp).read()
    txt = txt.replace("    csim       1", "    csim       0")
    txt = txt.replace("    cosim      1", "    cosim      0")
    txt = txt.replace("    validation 1", "    validation 0")
    txt = txt.replace("    export     0", "    export     1")
    open(bp, "w").write(txt)
    print("patched build_prj.tcl -> synth+export only")

    print("WROTE_ACCEL_PROJECT", OUT)
    # list the generated TCLs / driver so run_bitstream.bat knows the names
    for f in ("build_prj.tcl", "design.tcl", "axi_stream_design.tcl"):
        p = os.path.join(OUT, f)
        print(("  HAS " if os.path.exists(p) else "  --  ") + f)
    fw = os.path.join(OUT, "firmware")
    if os.path.isdir(fw):
        axi = [x for x in os.listdir(fw) if "axi" in x.lower()]
        print("  firmware axi files:", axi)


if __name__ == "__main__":
    main()
