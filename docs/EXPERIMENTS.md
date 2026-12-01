# Experiments, captures and evidence — step by step

Maps every handout deliverable (C.2–C.6) to a command. Run lab commands from the project folder
in WSL (`cd ~/cn-project`). `labtool.py` only uses the Python standard library, so `sudo python3` is fine.

Shortcut used below: `LAB=output/small/containerlab`

---

## Experiment 1 — VLSM vs fixed-length (address utilisation, waste, allocation time)

No simulator. Runs on any laptop.

```bash
python compare.py --runs 30
```

Produces `results/comparison.csv`, `comparison.md`, `utilization.png`, `wasted.png`, `routes.png`.
Three organisations (small 4 sites/15 subnets, medium 6/30, large 12/65) × three strategies.
Allocation time is the mean ± standard deviation of 30 runs.

What to say in the report: VLSM uses roughly 4–9× fewer addresses than fixed-length; for the medium and
large universities fixed-length **does not even fit** in the /16 (needs a /15). Hierarchical and flat
VLSM have the same utilisation, but only hierarchical summarises to one route per site.

---

## Experiment 2 — reachability and RTT under 3 network conditions (3 runs each)

Requires the deployed lab (see LAB_SETUP.md §4).

```bash
# quick check first: everything should be 100 % with no impairment
sudo python3 scripts/labtool.py ping-matrix $LAB

# the real experiment: 0 %, 2 %, 5 % loss on every WAN port, 3 runs each, IPv4 + IPv6
sudo python3 scripts/labtool.py sweep $LAB --loss 0 2 5 --runs 3

# second table (optional but nice): delay instead of loss
sudo python3 scripts/labtool.py sweep $LAB --delay 10 50 100 --runs 3
```

Each run = every host pings every other host (15 × 14 = 210 pairs per IP version, 10 pings each).
Output `results/experiment_summary_*.csv` already has **mean and standard deviation** per condition:

| Condition | Family | Pass rate % (mean ± sd) | RTT ms (mean ± sd) | Ping loss % (mean ± sd) |
|---|---|---|---|---|
| loss=0% | IPv4 | | | |
| loss=0% | IPv6 | | | |
| loss=2% | IPv4 | | | |
| … | | | | |

Notes for the report: loss is applied on each WAN port (both directions), so a path over *k* WAN links
loses more than one over 1 link — compare same-site, 1-hop and 2-hop pairs from `experiment_runs_*.csv`
if you want an extra graph. With `--delay D`, every WAN hop adds about 2·D ms to the RTT.

---

## Experiment 3 — routes before vs after summarisation (in the REAL routing tables)

```bash
# A) with summarisation (default)
python plan.py generate examples/university_small.yaml -o output/small
(cd output/small/containerlab && sudo containerlab deploy -t lab.clab.yml --reconfigure)
sleep 120   # FRR needs 1–2 min to fully start
sudo python3 scripts/labtool.py routes output/small/containerlab
sudo docker exec clab-sample-university-small-r1 vtysh -c "show ip route ospf"      # screenshot

# B) without summarisation
python plan.py generate examples/university_small.yaml -o output/small-nosum --no-summary
(cd output/small/containerlab && sudo containerlab destroy -t lab.clab.yml --cleanup)
(cd output/small-nosum/containerlab && sudo containerlab deploy -t lab.clab.yml)
sleep 120   # FRR needs 1–2 min to fully start
sudo python3 scripts/labtool.py routes output/small-nosum/containerlab
sudo docker exec clab-sample-university-small-r1 vtysh -c "show ip route ospf"      # screenshot
```

Expected (small university, per router): 3 inter-site `O IA` routes with summarisation vs 11 without
(plus the 4 WAN links and the router's own LANs either way). The tool predicts this in `plan.md`; the
experiment confirms it. Repeat once with `--routing static` if you want the static-routing comparison.

Optional: run the same with the medium org (`university_medium.yaml`, 6 routers, 30 hosts) to show
the effect grows with size.

---

## Experiment 4 (optional, advanced) — does summarisation hide a failure?

Shut one LAN on R2 and watch R1's routing table: with summarisation R1 keeps the /23 summary
(the failure is hidden from other sites — smaller tables, but traffic to the dead LAN is dropped at R2);
without summarisation the specific route disappears.

```bash
sudo ip netns exec clab-sample-university-small-r2 ip link set eth1 down
sudo docker exec clab-sample-university-small-r1 vtysh -c "show ip route 10.10.8.0/25"
sudo ip netns exec clab-sample-university-small-r2 ip link set eth1 up
```

---

## Packet captures (deliverable C.4) — at least one `.pcapng` per key protocol

Open **two** Ubuntu terminals: start the capture in one, create the traffic in the other.

| # | Protocol exchange | Capture | Traffic to generate (2nd terminal) | Annotate in the screenshot |
|---|---|---|---|---|
| 1 | ICMP echo across 2 routers | `labtool.py capture $LAB r2 eth5 --name icmp_v4 --filter icmp` | `docker exec clab-…-h1-v10 ping -c 4 10.10.10.2` | src/dst IP, TTL decreasing (64 → 62), type 8/0, id/seq |
| 2 | ICMPv6 echo + Neighbor Discovery | `… capture $LAB r1 eth1 --name icmpv6_nd --filter icmp6` | `docker exec clab-…-h1-v10 ip -6 neigh flush all` then `ping -c 4 2001:db8:acad:310::2` | NS/NA (type 135/136), echo 128/129, hop limit, /64 addresses |
| 3 | Traceroute | `… capture $LAB r1 eth5 --name traceroute --filter "icmp or udp"` | `labtool.py trace $LAB h1-v10 h3-v40` | UDP probes with TTL 1,2,3; ICMP type 11 *Time Exceeded* from each router |
| 4 | **OSPFv2 with the summary LSA** | `… capture $LAB r1 eth5 --name ospfv2 --filter "proto ospf" --seconds 30` | `docker exec clab-…-r2 vtysh -c "clear ip ospf process"` | Hello (area 0, hello 1/dead 4), DB Description, LS Request, **LS Update with a Type-3 Summary LSA for 10.10.8.0/23** ← proves summarisation |
| 5 | OSPFv3 (IPv6) | `… capture $LAB r1 eth5 --name ospfv3 --filter "ip6 proto 89" --seconds 30` | `docker exec clab-…-r2 vtysh -c "clear ipv6 ospf6 process"` | link-local sources, **Inter-Area-Prefix LSA for 2001:db8:acad:200::/56** |

(`labtool.py` = `sudo python3 scripts/labtool.py`; `clab-…` = `clab-sample-university-small`.)
Captures go to `captures/*.pcapng`. Annotate in Wireshark (expand the fields, screenshot,
draw arrows/labels in Paint or PowerPoint).

Packet Tracer extra (screenshots only, no pcapng): DHCP DORA and the ARP before the first ping in
**Simulation mode**.

---

## Evidence for C.2 (architecture diagram with addressing)

- `output/small/topology.mmd` → paste into <https://mermaid.live> → export PNG/SVG, **or**
- screenshot of the finished Packet Tracer canvas with labels (Place Note tool) showing subnets,
  IPs, ports — plus `plan.md` tables. Diagram must show subnets, IP addresses, ports, devices,
  routers/switches and protocol flows (OSPF areas, area 0 ring, summaries).

## Evidence for CLO-3 baseline (A)

Routing tables (`show ip route` on 2 routers) and one traceroute (`labtool.py trace …`) — both above.
