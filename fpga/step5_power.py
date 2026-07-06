#!/usr/bin/env python3
# ============================================================
# step5_power.py  (paper Step 5/8: post-implementation power + energy)
#
# For selected Pareto candidates, runs Vivado synth+implementation on the
# hls4ml-exported RTL (impl_power.tcl) and reports post-impl utilization,
# WNS, vectorless power, and Energy = Power_dynamic x Latency_core (eq 40).
#
# Proxy part xczu7ev by default (ECG_PART); re-run on xczu9eg once installed.
#   python fpga/step5_power.py                # default candidate set
#   python fpga/step5_power.py c6_c6_d4:25    # model:reuse selections
# ============================================================
import os, sys, csv, re, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hls4ml_zcu102 as drv

VIVADO = os.environ.get("ECG_VIVADO",
                        r"C:\AMDDesignTools\2026.1\Vivado\bin\vivado.bat")
PART = os.environ.get("ECG_PART", "xck26-sfvc784-2LV-c")
TCL = os.path.join(HERE, "impl_power.tcl")
HW_CSV = os.path.join(drv.REPO_ROOT, "fpga", "hardware_results.csv")
OUT_CSV = os.path.join(drv.REPO_ROOT, "fpga", "power_results.csv")

# default candidates (model, reuse): final pick + Pareto corners
DEFAULT = [("qkeras_c6_c6_d4_o8_a6", 25), ("qkeras_c4_c4_d4_o8_a6", 1),
           ("qkeras_c6_c6_d4_o8_a6", 1), ("qkeras_c8_c4_d6_o8_a4", 25)]


def latency_lookup():
    lat = {}
    with open(HW_CSV, newline="") as f:
        for r in csv.DictReader(f):
            lat[(r["model"], str(r["reuse"]))] = float(r["latency_core_us"])
    return lat


def parse_power(path):
    d = {}
    if not os.path.exists(path):
        return d
    txt = open(path, errors="ignore").read()
    for key, tag in [("total_power_W", "Total On-Chip Power \\(W\\)"),
                     ("dynamic_power_W", "Dynamic \\(W\\)"),
                     ("static_power_W", "Device Static \\(W\\)")]:
        m = re.search(tag + r"\s*\|\s*([\d.]+)", txt)
        if m:
            d[key] = float(m.group(1))
    return d


def parse_wns(path):
    if not os.path.exists(path):
        return None
    m = re.search(r"WNS\(ns\).*?\n.*?(-?\d+\.\d+)", open(path, errors="ignore").read())
    return float(m.group(1)) if m else None


def run_one(model, rf, lat):
    tag = f"{model}_rf{rf}"
    rtl = os.path.join(drv.OUT_ROOT, tag, "myproject_prj", "solution1", "syn", "verilog")
    outdir = os.path.join(drv.OUT_ROOT, tag, "impl_power")
    if not os.path.isdir(rtl):
        return {"model": model, "reuse": rf, "status": "no RTL (run stage-1 first)"}
    cached = os.path.exists(os.path.join(outdir, "power.rpt"))
    if cached:
        print(f"  [{tag}] cached report found -> re-parsing (no re-impl)", flush=True)
        ok = True
    else:
        env = dict(os.environ)
        env.update(RTL_DIR=rtl.replace("\\", "/"), PART=PART,
                   OUTDIR=outdir.replace("\\", "/"), CLK_NS=str(drv.CLOCK_PERIOD_NS))
        print(f"  [{tag}] implementing on {PART} ...", flush=True)
        r = subprocess.run([VIVADO, "-mode", "batch", "-nojournal", "-nolog",
                            "-notrace", "-source", TCL],
                           cwd=os.path.dirname(outdir), env=env, text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        ok = "IMPL_POWER_DONE" in r.stdout
        if not ok:
            print(r.stdout[-1500:])
    row = {"model": model, "reuse": rf, "part": PART,
           "latency_core_us": lat.get((model, str(rf)))}
    row.update(parse_power(os.path.join(outdir, "power.rpt")))
    row["wns_ns"] = parse_wns(os.path.join(outdir, "timing.rpt"))
    if row.get("dynamic_power_W") and row["latency_core_us"]:
        row["energy_per_inf_uJ"] = round(row["dynamic_power_W"] * row["latency_core_us"], 4)
    row["status"] = "ok" if ok else "FAILED (see impl_power/ logs)"
    return row


def main():
    args = sys.argv[1:]
    cands = DEFAULT
    if args:
        cands = []
        for a in args:
            m, rf = a.rsplit(":", 1)
            if not m.startswith("qkeras_"):
                m = "qkeras_" + m
            cands.append((m, int(rf)))
    lat = latency_lookup()
    rows = []
    print(f"Step 5 power on {PART}  ({len(cands)} candidates)")
    for model, rf in cands:
        rows.append(run_one(model, rf, lat))
        # incremental save
        cols = ["model", "reuse", "part", "latency_core_us", "total_power_W",
                "dynamic_power_W", "static_power_W", "energy_per_inf_uJ",
                "wns_ns", "status"]
        with open(OUT_CSV, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            for r in rows:
                w.writerow({k: r.get(k, "") for k in cols})
        print("   ", {k: rows[-1].get(k) for k in
                      ("dynamic_power_W", "total_power_W", "energy_per_inf_uJ", "status")})
    print(f"\nDone -> {OUT_CSV}")


if __name__ == "__main__":
    main()
