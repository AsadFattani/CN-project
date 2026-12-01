#!/usr/bin/env python3
"""
Lab helper for the containerlab / FRR deployment.  RUN INSIDE WSL2 / UBUNTU
with sudo (it uses docker, ip netns and tc).

All commands read <lab-dir>/lab_hosts.json, which plan.py writes next to
lab.clab.yml, so the script always knows the host names and addresses.

  # 1. reachability matrix: every host pings every other host, IPv4 + IPv6
  sudo python3 scripts/labtool.py ping-matrix output/small/containerlab

  # 2. count OSPF routes on every router (do it with and without summarisation)
  sudo python3 scripts/labtool.py routes output/small/containerlab

  # 3. traceroute between two hosts (for the "one traceroute" requirement)
  sudo python3 scripts/labtool.py trace output/small/containerlab h1-v10 h3-v40

  # 4. impair all WAN links with tc netem, or clear them
  sudo python3 scripts/labtool.py netem output/small/containerlab --loss 2 --delay 20
  sudo python3 scripts/labtool.py netem output/small/containerlab --clear

  # 5. full experiment: 3 conditions x 3 runs -> results/experiment_*.csv
  sudo python3 scripts/labtool.py sweep output/small/containerlab --loss 0 2 5 --runs 3

  # 6. packet capture on a router interface -> captures/<name>.pcapng
  sudo python3 scripts/labtool.py capture output/small/containerlab r1 eth5 --seconds 20

Add --dry-run to any command to only PRINT the commands it would run.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import shlex
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

DRY = False


# --------------------------------------------------------------------------
def sh(cmd: list[str], timeout: int = 60) -> subprocess.CompletedProcess:
    if DRY:
        print("DRY-RUN:", " ".join(shlex.quote(c) for c in cmd))
        return subprocess.CompletedProcess(cmd, 0, "", "")
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def load_lab(lab_dir: str) -> dict:
    path = Path(lab_dir) / "lab_hosts.json"
    if not path.exists():
        sys.exit(f"{path} not found - run plan.py generate first and point at its containerlab folder")
    return json.loads(path.read_text())


def container(lab: dict, node: str) -> str:
    return f"clab-{lab['lab']}-{node}"


PING_RE = re.compile(r"(\d+) packets transmitted, (\d+) (?:packets )?received")
RTT_RE = re.compile(r"= [\d.]+/([\d.]+)/[\d.]+/([\d.]+) ms")


def parse_ping(output: str) -> tuple[int, int, float | None]:
    """returns (sent, received, avg_rtt_ms)"""
    m = PING_RE.search(output)
    sent, recv = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
    r = RTT_RE.search(output)
    return sent, recv, (float(r.group(1)) if r else None)


# --------------------------------------------------------------------------
def ping_one(lab, src, dst, family, count, interval):
    target = dst["ipv4"] if family == 4 else dst["ipv6"]
    cmd = ["docker", "exec", container(lab, src["node"]), "ping", f"-{family}",
           "-c", str(count), "-i", str(interval), "-W", "1", target]
    p = sh(cmd, timeout=count * 2 + 10)
    sent, recv, rtt = parse_ping(p.stdout)
    return {"src": src["node"], "dst": dst["node"], "family": f"IPv{family}", "target": target,
            "sent": sent, "received": recv,
            "loss_pct": round(100.0 * (sent - recv) / sent, 1) if sent else 100.0,
            "avg_rtt_ms": rtt, "reachable": recv > 0}


def ping_matrix(lab, count=3, interval=0.2, families=(4, 6), workers=16):
    hosts = lab["hosts"]
    jobs = [(s, d, f) for f in families for s in hosts for d in hosts if s["node"] != d["node"]]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(lambda j: ping_one(lab, j[0], j[1], j[2], count, interval), jobs))
    return results


def summarize(results):
    out = {}
    for fam in ("IPv4", "IPv6"):
        rs = [r for r in results if r["family"] == fam]
        if not rs:
            continue
        rtts = [r["avg_rtt_ms"] for r in rs if r["avg_rtt_ms"] is not None]
        out[fam] = {
            "pairs": len(rs),
            "reachable": sum(r["reachable"] for r in rs),
            "pass_rate_pct": round(100.0 * sum(r["reachable"] for r in rs) / len(rs), 2),
            "mean_rtt_ms": round(statistics.mean(rtts), 3) if rtts else None,
            "mean_loss_pct": round(statistics.mean(r["loss_pct"] for r in rs), 2),
        }
    return out


def write_csv(rows, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def print_matrix(lab, results, family="IPv4"):
    names = [h["node"] for h in lab["hosts"]]
    ok = {(r["src"], r["dst"]): r["reachable"] for r in results if r["family"] == family}
    print(f"\n{family} reachability (row = source, column = destination)")
    print(" " * 8 + " ".join(n[-6:].rjust(6) for n in names))
    for s in names:
        cells = ["   -  " if s == d else ("  OK  " if ok.get((s, d)) else " FAIL ") for d in names]
        print(s[-7:].ljust(8) + " ".join(cells))


# --------------------------------------------------------------------------
def cmd_ping_matrix(a):
    lab = load_lab(a.lab_dir)
    fams = (4, 6) if a.family == "both" else (int(a.family),)
    t0 = time.time()
    res = ping_matrix(lab, a.count, a.interval, fams)
    if DRY:
        return
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    write_csv(res, Path(a.out) / f"ping_matrix_{stamp}.csv")
    for f in fams:
        print_matrix(lab, res, f"IPv{f}")
    print("\nsummary:", json.dumps(summarize(res), indent=2))
    print(f"took {time.time() - t0:.1f} s; CSV in {a.out}/ping_matrix_{stamp}.csv")


def cmd_routes(a):
    lab = load_lab(a.lab_dir)
    rows = []
    for r in lab["routers"]:
        row = {"router": r["node"]}
        for fam, cmd in (("ipv4", "show ip route json"), ("ipv6", "show ipv6 route json")):
            p = sh(["docker", "exec", container(lab, r["node"]), "vtysh", "-c", cmd])
            if DRY:
                continue
            table = json.loads(p.stdout or "{}")
            counts = {"ospf": 0, "connected": 0, "static": 0}
            for prefix, entries in table.items():
                if fam == "ipv6" and prefix.startswith("fe80"):
                    continue
                sel = [e for e in entries if e.get("selected")]
                if sel:
                    proto = sel[0].get("protocol", "")
                    if proto in ("ospf", "ospf6"):
                        counts["ospf"] += 1
                    elif proto in counts:
                        counts[proto] += 1
            row.update({f"{fam}_{k}": v for k, v in counts.items()})
            row[f"{fam}_total"] = sum(counts.values())
        rows.append(row)
    if DRY:
        return
    for row in rows:
        print(row)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    write_csv(rows, Path(a.out) / f"routes_{stamp}.csv")
    print(f"\nCSV in {a.out}/routes_{stamp}.csv   (tip: also run 'docker exec -it {container(lab, 'r1')} vtysh -c \"show ip route\"' for a screenshot)")


def cmd_trace(a):
    lab = load_lab(a.lab_dir)
    dst = next(h for h in lab["hosts"] if h["node"] == a.dst)
    for fam, addr in ((4, dst["ipv4"]), (6, dst["ipv6"])):
        p = sh(["docker", "exec", container(lab, a.src), "traceroute", f"-{fam}", "-n", addr], timeout=60)
        print(f"--- traceroute -{fam} {a.src} -> {a.dst} ({addr})\n{p.stdout}{p.stderr}")


def set_netem(lab, loss=0.0, delay=0.0, clear=False):
    """tc netem on BOTH directions of every WAN link (each router's WAN ports)."""
    for r in lab["routers"]:
        for ifname in r["wan_ifs"]:
            ns = container(lab, r["node"])
            if clear or (loss == 0 and delay == 0):
                sh(["ip", "netns", "exec", ns, "tc", "qdisc", "del", "dev", ifname, "root"])
            else:
                # delay is per direction per link -> RTT across one link grows by 2*delay
                sh(["ip", "netns", "exec", ns, "tc", "qdisc", "replace", "dev", ifname, "root",
                    "netem", "delay", f"{delay}ms", "loss", f"{loss}%"])


def cmd_netem(a):
    lab = load_lab(a.lab_dir)
    set_netem(lab, a.loss, a.delay, a.clear)
    if not DRY:
        print("netem cleared" if a.clear else f"netem set: loss {a.loss}% delay {a.delay} ms on all WAN ports")


def cmd_sweep(a):
    lab = load_lab(a.lab_dir)
    conditions = [("loss", v) for v in a.loss] if a.loss else [("delay", v) for v in a.delay]
    total = len(conditions) * a.runs
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    runs_csv = Path(a.out) / f"experiment_runs_{stamp}.csv"
    rows = []
    done = 0
    t0 = time.time()
    try:
        for kind, value in conditions:
            set_netem(lab, loss=value if kind == "loss" else 0, delay=value if kind == "delay" else 0)
            time.sleep(1)
            for run in range(1, a.runs + 1):
                res = ping_matrix(lab, a.count, a.interval, (4, 6))
                done += 1
                if DRY:
                    continue
                for fam, s in summarize(res).items():
                    rows.append({"condition": f"{kind}={value}{'%' if kind == 'loss' else 'ms'}",
                                 "run": run, "family": fam, **s})
                    print(rows[-1])
                write_csv(rows, runs_csv)          # saved after EVERY run
                left = (time.time() - t0) / done * (total - done)
                print(f"  -- run {done}/{total} done, about {left / 60:.1f} min left --")
    except KeyboardInterrupt:
        print("\nInterrupted - keeping the runs finished so far.")
    finally:
        set_netem(lab, clear=True)                 # never leave loss switched on
        if not DRY:
            print("netem cleared on all WAN ports")
    if DRY or not rows:
        return

    # mean +- standard deviation per condition (the table the handout asks for)
    agg = []
    for cond in dict.fromkeys(r["condition"] for r in rows):
        for fam in ("IPv4", "IPv6"):
            rs = [r for r in rows if r["condition"] == cond and r["family"] == fam]
            if not rs:
                continue
            def ms(key):
                vals = [r[key] for r in rs if r[key] is not None]
                if not vals:
                    return (None, None)
                return (round(statistics.mean(vals), 3),
                        round(statistics.stdev(vals), 3) if len(vals) > 1 else 0.0)
            pr, rtt, loss = ms("pass_rate_pct"), ms("mean_rtt_ms"), ms("mean_loss_pct")
            agg.append({"condition": cond, "family": fam, "runs": len(rs),
                        "pass_rate_mean": pr[0], "pass_rate_std": pr[1],
                        "rtt_ms_mean": rtt[0], "rtt_ms_std": rtt[1],
                        "loss_pct_mean": loss[0], "loss_pct_std": loss[1]})
    write_csv(agg, Path(a.out) / f"experiment_summary_{stamp}.csv")
    print("\nSUMMARY (mean ± std over runs)")
    for g in agg:
        print(f"  {g['condition']:<10} {g['family']}: pass {g['pass_rate_mean']}±{g['pass_rate_std']} %  "
              f"RTT {g['rtt_ms_mean']}±{g['rtt_ms_std']} ms  loss {g['loss_pct_mean']}±{g['loss_pct_std']} %")
    print(f"CSV in {a.out}/experiment_summary_{stamp}.csv  (per-run data: {runs_csv})")


def cmd_capture(a):
    lab = load_lab(a.lab_dir)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    name = a.name or f"{a.node}_{a.interface}_{datetime.now().strftime('%H%M%S')}"
    raw = out / f"{name}.pcap"
    ns = container(lab, a.node)
    cmd = ["timeout", str(a.seconds), "ip", "netns", "exec", ns, "tcpdump", "-i", a.interface,
           "-U", "-w", str(raw)]
    if a.filter:
        cmd += shlex.split(a.filter)
    print(f"capturing on {a.node}:{a.interface} for {a.seconds}s -> {raw}")
    print("  (generate traffic now in another terminal, e.g. labtool.py ping-matrix ...)")
    sh(cmd, timeout=a.seconds + 15)
    # tcpdump writes classic .pcap; the handout wants .pcapng -> convert with editcap
    pcapng = raw.with_suffix(".pcapng")
    p = sh(["editcap", "-F", "pcapng", str(raw), str(pcapng)])
    if p.returncode == 0:
        print(f"done -> {pcapng}  (open it in Wireshark)")
    else:
        print(f"done -> {raw}. editcap not found: open it in Wireshark and File > Save As > pcapng")


def main(argv=None):
    global DRY
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--out", default="results")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("ping-matrix"); p.add_argument("lab_dir")
    p.add_argument("--count", type=int, default=3); p.add_argument("--interval", type=float, default=0.2)
    p.add_argument("--family", choices=("4", "6", "both"), default="both")

    p = sub.add_parser("routes"); p.add_argument("lab_dir")

    p = sub.add_parser("trace"); p.add_argument("lab_dir"); p.add_argument("src"); p.add_argument("dst")

    p = sub.add_parser("netem"); p.add_argument("lab_dir")
    p.add_argument("--loss", type=float, default=0.0, help="percent")
    p.add_argument("--delay", type=float, default=0.0, help="ms, one way, per WAN port")
    p.add_argument("--clear", action="store_true")

    p = sub.add_parser("sweep"); p.add_argument("lab_dir")
    p.add_argument("--loss", type=float, nargs="*", help="e.g. 0 2 5")
    p.add_argument("--delay", type=float, nargs="*", help="e.g. 10 50 100")
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--count", type=int, default=10); p.add_argument("--interval", type=float, default=0.2)

    p = sub.add_parser("capture"); p.add_argument("lab_dir"); p.add_argument("node"); p.add_argument("interface")
    p.add_argument("--seconds", type=int, default=20); p.add_argument("--name")
    p.add_argument("--filter", help='tcpdump filter, e.g. "icmp or icmp6" or "proto ospf"')

    a = ap.parse_args(argv)
    DRY = a.dry_run
    if a.cmd == "capture" and a.out == "results":
        a.out = "captures"
    if a.cmd == "sweep" and not a.loss and not a.delay:
        a.loss = [0, 2, 5]
    {"ping-matrix": cmd_ping_matrix, "routes": cmd_routes, "trace": cmd_trace,
     "netem": cmd_netem, "sweep": cmd_sweep, "capture": cmd_capture}[a.cmd](a)


if __name__ == "__main__":
    main()
