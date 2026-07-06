#!/usr/bin/env python3
# ============================================================
# analyze_results.py
#
# Turns the raw stage-1 sweep (fpga/hardware_results.csv) into paper-ready
# evidence, per the paper's Sec VII-H/I:
#   - joins software-stage validation macro-F1 + ParamBits per model
#   - adds target/estimated clock + timing-met flag + core latency
#   - adds ZCU102 (xczu9eg) resource UTILIZATION %  (Step 6)
#   - computes the hardware PARETO front over (F1 max; latency/LUT/DSP/BRAM min)
#   - writes hardware_results_enriched.csv  and  Pareto scatter plots (Steps 7,9)
#
# These resource numbers are hls4ml/Vitis-HLS *estimates* synthesized on the
# same-family proxy part xczu7ev-ffvc1156-2-e; absolute LUT/FF/DSP/BRAM are
# valid for the ZU9EG family (-2 grade). Post-implementation Vivado numbers
# (Step 5) will differ and should replace these for the final camera-ready.
# ============================================================
import os
import csv

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HW_CSV   = os.path.join(REPO, "fpga", "hardware_results.csv")
SW_CSV   = os.path.join(REPO, "run5_top5_pareto_full_train",
                        "top5_pareto_full_train_summary.csv")
OUT_CSV  = os.path.join(REPO, "fpga", "hardware_results_enriched.csv")
FIG_DIR  = os.path.join(REPO, "fpga", "figs")

TARGET_CLOCK_NS = 5.0

# AMD Kria KV260 = XCK26 (xck26-sfvc784-2LV-c) fabric totals (from Vivado get_property)
ZCU102 = {"LUT": 117120, "FF": 234240, "DSP": 1248, "BRAM_18K": 288}


def load_sw():
    sw = {}
    with open(SW_CSV, newline="") as f:
        for r in csv.DictReader(f):
            sw[r["config_name"]] = {
                "val_macro_f1": float(r["val_macro_f1"]),
                "param_bits": int(r["param_bits_proxy"]),
            }
    return sw


def load_hw():
    with open(HW_CSV, newline="") as f:
        return [r for r in csv.DictReader(f) if r.get("status") == "ok"
                and r.get("hls_cycles")]


def enrich(rows, sw):
    out = []
    for r in rows:
        m = r["model"]
        e = {
            "model": m,
            "reuse": int(r["reuse"]),
            "val_macro_f1": sw.get(m, {}).get("val_macro_f1", ""),
            "param_bits": sw.get(m, {}).get("param_bits", ""),
            "latency_cycles": int(r["hls_cycles"]),
            "latency_core_us": float(r["latency_core_us"]),
            "target_clock_ns": TARGET_CLOCK_NS,
            "est_clock_ns": float(r["clk_est_ns"]),
            "timing_met": float(r["clk_est_ns"]) <= TARGET_CLOCK_NS,
            "LUT": int(r["LUT"]), "FF": int(r["FF"]),
            "DSP": int(r["DSP"]), "BRAM_18K": int(r["BRAM_18K"]),
        }
        for k in ("LUT", "FF", "DSP", "BRAM_18K"):
            e[k + "_pct"] = round(100.0 * e[k] / ZCU102[k], 2)
        # fits the target only if every resource is within 100 %
        e["fits"] = all(e[k + "_pct"] <= 100.0
                        for k in ("LUT", "FF", "DSP", "BRAM_18K"))
        out.append(e)
    return out


def pareto(rows):
    """Mark hardware-Pareto-optimal configs.
    Maximize val_macro_f1; minimize latency_core_us, LUT, DSP, BRAM_18K."""
    def dominates(a, b):
        ge = (a["val_macro_f1"] >= b["val_macro_f1"] and
              a["latency_core_us"] <= b["latency_core_us"] and
              a["LUT"] <= b["LUT"] and a["DSP"] <= b["DSP"] and
              a["BRAM_18K"] <= b["BRAM_18K"])
        strict = (a["val_macro_f1"] > b["val_macro_f1"] or
                  a["latency_core_us"] < b["latency_core_us"] or
                  a["LUT"] < b["LUT"] or a["DSP"] < b["DSP"] or
                  a["BRAM_18K"] < b["BRAM_18K"])
        return ge and strict
    for a in rows:
        a["hw_pareto"] = not any(dominates(b, a) for b in rows if b is not a)
    return rows


def write_csv(rows):
    cols = ["model", "reuse", "val_macro_f1", "param_bits",
            "latency_cycles", "latency_core_us", "target_clock_ns",
            "est_clock_ns", "timing_met",
            "LUT", "LUT_pct", "FF", "FF_pct",
            "DSP", "DSP_pct", "BRAM_18K", "BRAM_18K_pct", "fits", "hw_pareto"]
    with open(OUT_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in cols})


def make_plots(rows):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception as ex:
        print("[warn] matplotlib unavailable, skipping plots:", ex)
        return
    os.makedirs(FIG_DIR, exist_ok=True)
    models = sorted(set(r["model"] for r in rows))
    cmap = {m: c for m, c in zip(models, plt.cm.tab10.colors)}
    for res in ("LUT", "DSP", "BRAM_18K"):
        fig, ax = plt.subplots(figsize=(7, 5))
        for m in models:
            pts = [(r["latency_core_us"], r[res]) for r in rows if r["model"] == m]
            xs, ys = zip(*sorted(pts))
            ax.scatter(xs, ys, label=m.replace("qkeras_", ""),
                       color=cmap[m], s=45)
        # 2D min-min Pareto frontier over (latency, resource)
        pf = sorted(rows, key=lambda r: (r["latency_core_us"], r[res]))
        front, best = [], float("inf")
        for r in pf:
            if r[res] < best:
                best = r[res]; front.append((r["latency_core_us"], r[res]))
        if front:
            fx, fy = zip(*front)
            ax.step(fx, fy, where="post", color="black", lw=1.2,
                    ls="--", label="Pareto frontier")
        ax.set_xlabel("Core latency (us)  @ 5 ns target")
        ax.set_ylabel(res + ("  (BRAM18K)" if res == "BRAM_18K" else ""))
        ax.set_title(f"Hardware trade-off: latency vs {res}  (ZCU102, HLS est.)")
        ax.legend(fontsize=7); ax.grid(alpha=0.3)
        fig.tight_layout()
        p = os.path.join(FIG_DIR, f"pareto_latency_vs_{res}.png")
        fig.savefig(p, dpi=150); plt.close(fig)
        print("  wrote", p)


def main():
    sw = load_sw()
    rows = pareto(enrich(load_hw(), sw))
    write_csv(rows)
    print(f"Enriched -> {OUT_CSV}\n")
    hdr = f"{'model':22} {'rf':>3} {'F1':>6} {'lat_us':>7} {'LUT%':>6} {'DSP%':>5} {'BRAM%':>6} {'fit':>3} {'PF':>3}"
    print(hdr); print("-" * len(hdr))
    for r in sorted(rows, key=lambda r: (r["model"], r["reuse"])):
        print(f"{r['model']:22} {r['reuse']:>3} {r['val_macro_f1']:>6.3f} "
              f"{r['latency_core_us']:>7.2f} {r['LUT_pct']:>6.1f} {r['DSP_pct']:>5.1f} "
              f"{r['BRAM_18K_pct']:>6.1f} {'Y' if r['fits'] else 'NO':>3} "
              f"{'*' if r['hw_pareto'] else '':>3}")
    pf = [r for r in rows if r["hw_pareto"]]
    print(f"\nHardware Pareto-optimal configs ({len(pf)}):")
    for r in sorted(pf, key=lambda r: r["latency_core_us"]):
        print(f"  {r['model']} rf{r['reuse']}: F1={r['val_macro_f1']:.3f} "
              f"lat={r['latency_core_us']:.1f}us LUT={r['LUT']}({r['LUT_pct']}%) "
              f"DSP={r['DSP']}({r['DSP_pct']}%) BRAM18={r['BRAM_18K']}({r['BRAM_18K_pct']}%)")
    print()
    make_plots(rows)


if __name__ == "__main__":
    main()
