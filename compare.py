#!/usr/bin/env python3
"""
Experiment 1 - VLSM vs fixed-length subnetting  (no simulator needed)

For each organisation (small / medium / large) and each strategy
(hierarchical VLSM, flat VLSM, fixed-length) this measures:
  * address utilisation % and wasted addresses
  * whether the plan fits in the given block at all
  * inter-site routes before / after summarisation (IPv4 + IPv6)
  * allocation time (mean and standard deviation over --runs runs)
  * validation result (overlaps / undersized subnets)

Output:  results/comparison.csv, results/comparison.md, results/*.png

  python compare.py                       # all three examples, 30 timing runs
  python compare.py --runs 100 examples/university_small.yaml
"""
from __future__ import annotations

import argparse
import copy
import csv
import ipaddress
import statistics
from pathlib import Path

from planner import STRATEGIES, AllocationError, build_plan, load_org

DEFAULT_ORGS = ["examples/university_small.yaml",
                "examples/university_medium.yaml",
                "examples/university_large.yaml"]
LABEL = {"hierarchical": "VLSM (hierarchical)", "flat": "VLSM (flat)", "fixed": "Fixed-length"}


def run_one(org, strategy, runs):
    """Returns (result, fits_in_block, block_used). If the plan does not fit
    (happens with fixed-length) we re-run on a bigger block so we can still
    report its utilisation, and record that it did not fit."""
    fits = True
    work = org
    try:
        result = build_plan(org, strategy)
    except AllocationError:
        fits = False
        work = copy.deepcopy(org)
        block = org.ipv4_block
        while True:                                   # grow the block until it fits
            block = block.supernet()
            work.ipv4_block = block
            try:
                result = build_plan(work, strategy)
                break
            except AllocationError:
                if block.prefixlen <= 8:
                    raise
    times = []
    for _ in range(runs):
        times.append(build_plan(work, strategy)["allocation_ms"])
    return result, fits, work.ipv4_block, times


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("orgs", nargs="*", default=DEFAULT_ORGS)
    ap.add_argument("--runs", type=int, default=30, help="timing repetitions per case")
    ap.add_argument("--out", default="results")
    args = ap.parse_args(argv)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for path in args.orgs:
        org = load_org(path)
        for strategy in STRATEGIES:
            res, fits, block_used, times = run_one(org, strategy, args.runs)
            u, r4, r6 = res["utilization"], res["routes_v4"], res["routes_v6"]
            rows.append({
                "organization": org.name,
                "sites": len(org.sites),
                "subnets": u["subnets"],
                "strategy": LABEL[strategy],
                "given_block": str(org.ipv4_block),
                "fits_in_given_block": "yes" if fits else f"NO (needs {block_used})",
                "usable_needed": u["usable_needed"],
                "usable_allocated": u["usable_allocated"],
                "wasted": u["wasted"],
                "utilization_pct": u["utilization_pct"],
                "routes_v4_before": r4["total_before"],
                "routes_v4_after": r4["total_after"],
                "routes_v6_after": r6["total_after"],
                "route_reduction_pct": r4["reduction_pct"],
                "alloc_ms_mean": round(statistics.mean(times), 3),
                "alloc_ms_stdev": round(statistics.stdev(times), 3) if len(times) > 1 else 0.0,
                "alloc_ms_min": round(min(times), 3),
                "alloc_ms_max": round(max(times), 3),
                "runs": len(times),
                "validation": "OK" if not res["errors"] else f"{len(res['errors'])} errors",
            })
            print(f"{org.name:<30} {LABEL[strategy]:<20} util {u['utilization_pct']:>6} %  "
                  f"wasted {u['wasted']:>6}  routes {r4['total_before']:>4}->{r4['total_after']:<4} "
                  f"time {statistics.mean(times):.2f}±{rows[-1]['alloc_ms_stdev']:.2f} ms  "
                  f"fits={rows[-1]['fits_in_given_block']}")

    with open(out / "comparison.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    cols = ["organization", "strategy", "fits_in_given_block", "utilization_pct", "wasted",
            "routes_v4_before", "routes_v4_after", "alloc_ms_mean", "alloc_ms_stdev", "runs"]
    with open(out / "comparison.md", "w", encoding="utf-8") as fh:
        fh.write("| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n")
        for r in rows:
            fh.write("| " + " | ".join(str(r[c]) for c in cols) + " |\n")

    try:
        make_charts(rows, out)
    except ImportError:
        print("(matplotlib not installed - skipped charts)")
    print(f"\nwritten: {out}/comparison.csv, comparison.md and charts")


def make_charts(rows, out: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    orgs = list(dict.fromkeys(r["organization"] for r in rows))
    strategies = list(LABEL.values())
    colors = {"VLSM (hierarchical)": "#2a6fdb", "VLSM (flat)": "#7fb0f0", "Fixed-length": "#d9822b"}
    width = 0.26

    def bar_chart(metric, ylabel, title, fname):
        fig, ax = plt.subplots(figsize=(8, 4.5))
        for i, st in enumerate(strategies):
            vals = [next(r[metric] for r in rows if r["organization"] == o and r["strategy"] == st) for o in orgs]
            xs = [k + (i - 1) * width for k in range(len(orgs))]
            bars = ax.bar(xs, vals, width, label=st, color=colors[st])
            ax.bar_label(bars, fmt="%g", fontsize=8, padding=2)
        ax.set_xticks(range(len(orgs)))
        ax.set_xticklabels([o.replace(" (", "\n(") for o in orgs])
        ax.set_ylabel(ylabel)
        ax.margins(y=0.12)
        ax.set_title(title)
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=3)
        fig.tight_layout()
        fig.savefig(out / fname, dpi=150)
        plt.close(fig)

    bar_chart("utilization_pct", "Utilisation (%)", "IPv4 address utilisation: VLSM vs fixed-length", "utilization.png")
    bar_chart("wasted", "Wasted usable addresses", "Wasted IPv4 addresses", "wasted.png")

    # routes before/after (hierarchical vs flat)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    labels = ["No summarisation", "Summarised: VLSM flat", "Summarised: VLSM hierarchical"]
    for i, lab in enumerate(labels):
        vals = []
        for o in orgs:
            h = next(r for r in rows if r["organization"] == o and r["strategy"] == "VLSM (hierarchical)")
            f = next(r for r in rows if r["organization"] == o and r["strategy"] == "VLSM (flat)")
            vals.append([h["routes_v4_before"], f["routes_v4_after"], h["routes_v4_after"]][i])
        xs = [k + (i - 1) * width for k in range(len(orgs))]
        bars = ax.bar(xs, vals, width, label=lab, color=["#999999", "#7fb0f0", "#2a6fdb"][i])
        ax.bar_label(bars, fontsize=8, padding=2)
    ax.set_xticks(range(len(orgs)))
    ax.set_xticklabels([o.replace(" (", "\n(") for o in orgs])
    ax.set_ylabel("Inter-site IPv4 routes (sum over all routers)")
    ax.set_title("Routing-table size before and after summarisation")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=3)
    fig.tight_layout()
    fig.savefig(out / "routes.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
