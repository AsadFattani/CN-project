#!/usr/bin/env python3
"""
CS3001 Project 16 - IPv4/IPv6 Address Planner (command line)

Examples
--------
  # full plan + Packet Tracer + FRR/containerlab configs
  python plan.py generate examples/university_small.yaml -o output/small

  # same plan, static routing, no summarisation (for the before/after test)
  python plan.py generate examples/university_small.yaml -o output/small-static --routing static --no-summary

  # just print the table, write nothing
  python plan.py show examples/university_small.yaml --strategy fixed

  # check a hand-written plan for overlapping subnets
  python plan.py audit examples/audit_bad_plan.csv
"""
from __future__ import annotations

import argparse
import sys

from planner import STRATEGIES, AllocationError, InputError, build_plan, load_org
from planner.render import write_all
from planner.validate import audit_csv


def print_table(result: dict) -> None:
    org = result["org"]
    print(f"\n{org.name}   strategy={result['strategy']}   block={org.ipv4_block}   v6={org.ipv6_prefix}")
    print("-" * 118)
    print(f"{'Site':<18}{'Subnet':<15}{'VLAN':>5}{'Hosts':>7}{'Need':>6}  {'Network':<18}{'Gateway':<15}{'IPv6 /64':<28}")
    print("-" * 118)
    for site in org.sites:
        for s in site.subnets:
            print(f"{site.name[:17]:<18}{s.name[:14]:<15}{s.vlan:>5}{s.hosts:>7}{s.usable_needed:>6}  "
                  f"{str(s.network):<18}{str(s.gateway):<15}{str(s.network6):<28}")
    for l in org.links:
        print(f"{'WAN':<18}{l.label[:14]:<15}{'':>5}{2:>7}{2:>6}  {str(l.network):<18}{'':<15}{str(l.network6):<28}")
    u = result["utilization"]
    r4, r6 = result["routes_v4"], result["routes_v6"]
    print("-" * 118)
    print(f"utilisation {u['utilization_pct']} %  (needed {u['usable_needed']} / allocated {u['usable_allocated']}, "
          f"wasted {u['wasted']})")
    print(f"inter-site routes IPv4 {r4['total_before']} -> {r4['total_after']} ({r4['reduction_pct']} % fewer), "
          f"IPv6 {r6['total_before']} -> {r6['total_after']}")
    print(f"allocation time {result['allocation_ms']:.2f} ms")
    if result["errors"]:
        print("\nVALIDATION ERRORS:")
        for e in result["errors"]:
            print("  -", e)
    else:
        print("validation: OK (no overlaps, all subnets big enough)")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="IPv4/IPv6 VLSM address planner + config generator")
    sub = p.add_subparsers(dest="cmd", required=True)

    for name in ("generate", "show"):
        sp = sub.add_parser(name)
        sp.add_argument("input", help="organisation YAML file")
        sp.add_argument("--strategy", choices=STRATEGIES, default="hierarchical")
        if name == "generate":
            sp.add_argument("-o", "--out", required=True, help="output folder")
            sp.add_argument("--routing", choices=("ospf", "static"), default="ospf")
            sp.add_argument("--no-summary", action="store_true", help="do not summarise routes")
            sp.add_argument("--target", choices=("pt", "frr", "both"), default="both")

    sa = sub.add_parser("audit", help="find overlapping networks in a CSV (columns: label,network)")
    sa.add_argument("csv")

    args = p.parse_args(argv)

    if args.cmd == "audit":
        problems = audit_csv(args.csv)
        for pr in problems:
            print("  -", pr)
        print(f"{len(problems)} problem(s) found")
        return 1 if problems else 0

    try:
        org = load_org(args.input)
        result = build_plan(org, args.strategy)
    except (InputError, AllocationError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    print_table(result)
    if args.cmd == "generate":
        targets = ("pt", "frr") if args.target == "both" else (args.target,)
        out = write_all(result, args.out, routing=args.routing,
                        summarize=not args.no_summary, targets=targets)
        print(f"\nfiles written to {out}/")
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
