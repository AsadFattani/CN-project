#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Live-demo driver. Shows each command, waits for Enter, then runs it.
# Nobody has to type during the demo. All output is shown in full.
#
#   cd ~/cn-project && source .venv/bin/activate
#   bash scripts/demo.sh check     # 30 min before: is everything ready?
#   bash scripts/demo.sh affan     # part 1  - addressing plan, VLSM vs fixed, overlaps
#   bash scripts/demo.sh omer      # part 2  - IPv6, configs, OSPF + summarisation
#   bash scripts/demo.sh asad      # part 3  - live network, ping matrix, traceroute, netem
#
# Press Enter to run a step, type s + Enter to skip it.
# ---------------------------------------------------------------------------
set -u
LAB=output/small/containerlab
C=clab-sample-university-small        # container name prefix
PY=${PYTHON:-python3}

bold() { printf '\n\033[1;36m%s\033[0m\n' "$*"; }
# open a file in its Windows app (Wireshark, Photos...). Path converted with wslpath.
open_win() {
  if [ -f "$1" ]; then explorer.exe "$(wslpath -w "$1")"; echo "opened $1 in Windows"
  else echo "MISSING: $1  (create it first, see docs/EXPERIMENTS.md)"; fi
}
table() { if command -v column >/dev/null; then column -s, -t < "$1"; else cat "$1"; fi; }
step() {
  printf '\n\033[1;33m$ %s\033[0m' "$*"
  read -r -p "   [Enter=run, s=skip] " ans
  [ "$ans" = "s" ] && return
  eval "$@"
}

case "${1:-}" in
# ---------------------------------------------------------------------------
check)
  sudo -v
  bold "Containers running? (expect 19)"
  sudo docker ps --filter "name=$C" --format '{{.Names}}' | wc -l
  bold "OSPF neighbours on r1 (expect 2 x Full)"
  sudo docker exec $C-r1 vtysh -c "show ip ospf neighbor"
  bold "Quick reachability (expect 0% loss)"
  sudo docker exec $C-h1-v10 ping -c 2 -W 1 10.10.10.130 | tail -2
  sudo docker exec $C-h1-v10 ping -6 -c 2 -W 1 2001:db8:acad:340::2 | tail -2
  bold "Leftover netem? (expect: no 'netem' lines)"
  for r in r1 r2 r3 r4; do sudo ip netns exec $C-$r tc qdisc show | grep netem; done
  bold "Evidence files present?"
  ls results/ captures/ 2>/dev/null
  ;;
# ---------------------------------------------------------------------------
affan)
  bold "PART 1 - the requirements file (input)"
  step "cat examples/university_small.yaml"
  bold "Generate the plan: VLSM largest-first, IPv6, validation, metrics"
  step "$PY plan.py show examples/university_small.yaml"
  bold "Same block, fixed-length subnetting (the baseline)"
  step "$PY plan.py show examples/university_small.yaml --strategy fixed"
  bold "Bigger university: fixed-length does not even fit"
  step "$PY plan.py show examples/university_medium.yaml --strategy fixed"
  bold "Experiment 1 table (3 organisations x 3 strategies, 30 timing runs)"
  step "cat results/comparison.md"
  bold "Same results as charts (opens in Windows)"
  step "open_win results/utilization.png"
  step "open_win results/routes.png"
  bold "Overlap detection on a hand-made (broken) plan"
  step "cat examples/audit_bad_plan.csv"
  step "$PY plan.py audit examples/audit_bad_plan.csv"
  bold "Correctness tests"
  step "$PY -m unittest discover -s tests -v"
  ;;
# ---------------------------------------------------------------------------
omer)
  sudo -v
  bold "PART 2 - generated router config (FRR), see area range = summarisation"
  step "cat $LAB/r1/frr.conf"
  bold "Same plan as Cisco IOS for Packet Tracer"
  step "cat output/small/packet-tracer/R1.txt"
  bold "OSPF is up: 2 neighbours on the ring"
  step "sudo docker exec $C-r1 vtysh -c 'show ip ospf neighbor'"
  bold "Routing table: ONE summary route per remote campus (O IA)"
  step "sudo docker exec $C-r1 vtysh -c 'show ip route ospf'"
  step "sudo docker exec $C-r1 vtysh -c 'show ipv6 route ospf6'"
  bold "Summary LSAs in the database"
  step "sudo docker exec $C-r1 vtysh -c 'show ip ospf database summary'"
  bold "Route count measured: with summarisation"
  step "sudo $PY scripts/labtool.py routes $LAB"
  bold "The summary on the wire: open the OSPF capture in Wireshark"
  echo "   In Wireshark: filter  ospf.msg == 4  -> LS Update -> Summary-LSA 10.10.8.0 /23"
  step "open_win captures/ospfv2.pcapng"
  ;;
# ---------------------------------------------------------------------------
asad)
  sudo -v
  bold "PART 3 - the generated network is running (4 routers, 15 hosts)"
  step "sudo containerlab inspect -t $LAB/lab.clab.yml"
  bold "One host pings another campus, IPv4 and IPv6"
  step "sudo docker exec $C-h1-v10 ping -c 3 10.10.10.130"
  step "sudo docker exec $C-h1-v10 ping -6 -c 3 2001:db8:acad:340::2"
  bold "Traceroute across the routers"
  step "sudo $PY scripts/labtool.py trace $LAB h1-v10 h3-v40"
  bold "Full reachability matrix: 15 x 14 pairs, IPv4 + IPv6"
  step "sudo $PY scripts/labtool.py ping-matrix $LAB --count 2"
  bold "Impairment on the router links with tc netem: 5 % loss + 20 ms delay"
  step "sudo $PY scripts/labtool.py netem $LAB --loss 5 --delay 20"
  step "sudo ip netns exec $C-r1 tc qdisc show dev eth5"
  step "sudo docker exec $C-h1-v10 ping -c 10 -i 0.2 10.10.10.130"
  step "sudo $PY scripts/labtool.py netem $LAB --clear"
  bold "Experiment 2 results: 3 conditions x 3 runs, mean +- std"
  step "table \$(ls -t results/experiment_summary_*.csv | head -1)"
  ;;
*)
  echo "usage: bash scripts/demo.sh check|affan|omer|asad"
  ;;
esac
