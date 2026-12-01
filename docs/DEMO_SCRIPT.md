# Live demo script (~11 minutes)

Every command is pre-loaded in `scripts/demo.sh`: it shows a command and runs it when you press Enter.
**Nobody types during the demo.** Each person drives the keyboard for their own part.

All output is shown in full (files are printed with `cat`). Scroll the terminal up if a file is longer than the screen.

```bash
cd ~/cn-project && source .venv/bin/activate
bash scripts/demo.sh affan     # Part 1
bash scripts/demo.sh omer      # Part 2
bash scripts/demo.sh asad      # Part 3
```

---

## Where everything is

There are **two copies** of the project. Use the **Ubuntu copy** for the whole demo: it is the one the lab
and all your results/captures live in.

| What | Ubuntu path (terminal) | Same file from Windows (Explorer, Wireshark, image viewer) |
|---|---|---|
| Project folder | `~/cn-project` | `\\wsl$\Ubuntu-24.04\home\<ubuntu-user>\cn-project` |
| Demo commands | `~/cn-project/scripts/demo.sh` | `…\cn-project\scripts\demo.sh` |
| Input file | `~/cn-project/examples/university_small.yaml` | `…\cn-project\examples\university_small.yaml` |
| Medium input | `~/cn-project/examples/university_medium.yaml` | `…\cn-project\examples\university_medium.yaml` |
| Broken plan (audit) | `~/cn-project/examples/audit_bad_plan.csv` | `…\cn-project\examples\audit_bad_plan.csv` |
| Addressing plan | `~/cn-project/output/small/plan.md` | `…\cn-project\output\small\plan.md` |
| FRR router configs | `~/cn-project/output/small/containerlab/r1/frr.conf` (r2, r3, r4 alike) | `…\cn-project\output\small\containerlab\r1\frr.conf` |
| Lab topology file | `~/cn-project/output/small/containerlab/lab.clab.yml` | `…\cn-project\output\small\containerlab\lab.clab.yml` |
| Packet Tracer configs | `~/cn-project/output/small/packet-tracer/R1.txt` | `…\cn-project\output\small\packet-tracer\R1.txt` |
| Topology diagram | `~/cn-project/diagram/topology.png` (export from `output/small/topology.mmd`) | `…\cn-project\diagram\topology.png` |
| Experiment 1 table + charts | `~/cn-project/results/comparison.md`, `utilization.png`, `routes.png` | `…\cn-project\results\` |
| Experiment 2 table | `~/cn-project/results/experiment_summary_<date-time>.csv` (newest one) | `…\cn-project\results\` |
| Route counts | `~/cn-project/results/routes_<date-time>.csv` | `…\cn-project\results\` |
| OSPF capture | `~/cn-project/captures/ospfv2.pcapng` | `…\cn-project\captures\ospfv2.pcapng` |
| Other captures | `~/cn-project/captures/*.pcapng` | `…\cn-project\captures\` |

`<ubuntu-user>` is the name before `@` in your Ubuntu prompt. If your distro is called something else,
type `\\wsl$` in Explorer's address bar and click it.

**Fastest way to open a file in Windows without hunting for it**: from the Ubuntu terminal, inside `~/cn-project`
(`wslpath -w` converts the Linux path to a Windows one; without it Explorer just opens Documents):

```bash
explorer.exe "$(wslpath -w results)"              # opens the results folder in Windows Explorer
explorer.exe "$(wslpath -w captures)"             # opens the captures folder
explorer.exe "$(wslpath -w captures/ospfv2.pcapng)"   # opens the capture straight in Wireshark
explorer.exe "$(wslpath -w results/utilization.png)"  # opens the chart in the Photos app
```

---

## 30 minutes before

1. Start Ubuntu. Deploy the lab **now** (first deploy is slow):
   `cd ~/cn-project/output/small/containerlab && sudo containerlab deploy -t lab.clab.yml --reconfigure`, then `cd ~/cn-project`.
   Always use `--reconfigure`: after a laptop restart or `wsl --shutdown` the containers come back **without their cables**, and this rebuilds them.
2. Wait **2 minutes** (FRR's startup), then `bash scripts/demo.sh check`: 19 containers, 2 Full neighbours, 0 % loss, no leftover netem.
3. Make sure these exist (run them earlier if not, see EXPERIMENTS.md):
   `results/comparison.md`, `results/experiment_summary_*.csv`, `captures/ospfv2.pcapng`.
4. Open in advance, each in its own window, from `~/cn-project`:
   - `explorer.exe "$(wslpath -w captures/ospfv2.pcapng)"` (Wireshark, for Omer)
   - `explorer.exe "$(wslpath -w results/utilization.png)"` and `explorer.exe "$(wslpath -w results/routes.png)"` (charts, for Affan)
   - `explorer.exe "$(wslpath -w diagram/topology.png)"` (diagram, for the opening)
5. Terminal font size up (Ctrl + scroll), dark text on light background is easiest on a projector.
6. Backup on a USB/phone: screenshots of every step and a screen recording of one full rehearsal.

---

## Opening (30 s) — anyone

> "Our project is an IPv4/IPv6 address planner. You give it a university's requirements — campuses,
> departments, host counts and growth — plus an IPv4 block and an IPv6 /48. It produces the complete
> addressing plan, checks it for overlaps, generates the router configurations, and we prove the plan
> works by deploying it as a real routed network and testing reachability. Three parts: the planner,
> the configurations and routing, and the live network."

Show the topology diagram for 10 seconds while saying this: `~/cn-project/diagram/topology.png`
(already open from the checklist).

---

## Part 1 — Affan: the planner (3½ min) · `bash scripts/demo.sh affan`

Runs in: Ubuntu terminal, folder `~/cn-project` (venv activated).

| Step | On screen | File / location | Say (short) |
|---|---|---|---|
| 1 | the YAML file | `examples/university_small.yaml` | "4 campuses, 15 departments. Each has a host count; growth defaults to 20 %, some override it. A /16 for IPv4, a /48 for IPv6, and one reserved /24 the tool must not touch." |
| 2 | `plan.py show` | reads `examples/university_small.yaml` (prints, writes nothing) | "Sizing: hosts × growth, +1 gateway, +2 network/broadcast, round up to a power of two. Allocation is **largest first**, so every block lands on its boundary with no gaps. Point at: Student-WiFi 250 → 300 with growth → **/23**. Bottom line: **68 % utilisation, validation OK, a few milliseconds**." |
| 3 | fixed-length | same input file | "Same block, fixed-length: every subnet must be a /23, so utilisation drops to **14.8 %** and **8 258** addresses are wasted." |
| 4 | medium, fixed | `examples/university_medium.yaml` | "For the medium university fixed-length **does not even fit** in the /16 — it needs a /15. VLSM fits with room to spare." |
| 5 | comparison table (+ switch to the chart window) | `results/comparison.md`, `results/utilization.png` | "Experiment 1: three organisations × three strategies, allocation time averaged over **30 runs**. VLSM stays at 66–73 %, fixed-length 7–19 %." |
| 6 | audit | `examples/audit_bad_plan.csv` | "The overlap detector also checks plans typed by hand: it finds the overlap, the duplicate, the subnet nested inside another, and the invalid prefix — **5 problems**." |
| 7 | tests | `tests/test_planner.py` | "14 automated tests check every subnet is big enough, aligned, inside the block and non-overlapping." |

Hand-off: *"So that's the plan. Omer will show how it becomes router configuration."*

---

## Part 2 — Omer: IPv6, configs, routing (3½ min) · `bash scripts/demo.sh omer`

Runs in: Ubuntu terminal, folder `~/cn-project`. Step 9 is in the Wireshark window.

| Step | On screen | File / location | Say |
|---|---|---|---|
| 1 | `frr.conf` top | `output/small/containerlab/r1/frr.conf` | "Every interface address comes straight from the plan. IPv6 is **nibble aligned**: /48 → /56 per campus → /64 per VLAN, so campus 1 VLAN 10 is `2001:db8:acad:110::/64` — in `110`, the 1 is the campus and 10 is the VLAN. You can read the plan from the address." |
| 2 | `router ospf` | same file | "OSPF multi-area: WAN ring is area 0, each campus is its own area, so each campus router is an ABR. `area 1 range 10.10.0.0/22` advertises the **whole campus as one route**." |
| 3 | IOS `R1.txt` | `output/small/packet-tracer/R1.txt` | "The same plan is also generated as Cisco IOS for Packet Tracer — router-on-a-stick sub-interfaces and DHCP pools." |
| 4 | `show ip ospf neighbor` | live router `clab-sample-university-small-r1` | "Two neighbours, both Full — the ring is up." |
| 5 | `show ip route ospf` | live router r1 | "R1 sees **one O IA route per remote campus**: 10.10.4.0/22, 10.10.8.0/23, 10.10.10.0/23 — 3 routes instead of 11." |
| 6 | `show ipv6 route ospf6` | live router r1 | "Same for IPv6: one /56 per campus." |
| 7 | summary LSAs | live router r1 | "These are the Type-3 summary LSAs the ABRs create." |
| 8 | `labtool routes` | all 4 routers; saves `results/routes_<date-time>.csv` | "Measured over all routers: inter-campus routes **45 → 12, a 73 % reduction**, matching the tool's prediction." |
| 9 | **Wireshark** `ospfv2.pcapng` | `captures/ospfv2.pcapng` (Windows: `…\cn-project\captures\ospfv2.pcapng`) | Type `ospf.msg == 4` in the filter bar, click an LS Update → expand → Summary LSA. "Here is the same summary on the wire: LSA type 3, link-state ID 10.10.8.0, mask /23." |

Hand-off: *"Now Asad will show the network actually carries traffic."*

---

## Part 3 — Asad: the live network (3½ min) · `bash scripts/demo.sh asad`

Runs in: Ubuntu terminal, folder `~/cn-project`.

| Step | On screen | File / location | Say |
|---|---|---|---|
| 1 | `containerlab inspect` | `output/small/containerlab/lab.clab.yml` | "This is the generated network running in containerlab: 4 FRR routers and one host per department — 15 hosts." |
| 2 | ping v4 + v6 | host `h1-v10` (10.10.0.2) → `h3-v40` (10.10.10.130 / 2001:db8:acad:340::2) | "A Student-WiFi host on Main Campus pinging the Business School, over IPv4 and IPv6." |
| 3 | traceroute | `h1-v10` → `h3-v40` | "Traceroute crosses R1 → R2 or R4 → R3. Two paths of equal cost on the ring, so OSPF can use either." |
| 4 | ping matrix | saves `results/ping_matrix_<date-time>.csv` | "Every host pings every other host, both IP versions: 420 tests. **Reachability pass rate 100 %.**" (only say 100 % if your run shows it) |
| 5 | netem on + `tc qdisc show` | WAN ports of r1–r4 (r1: eth5, eth6) | "Impairments are applied with `tc netem` on the router links, as the handout requires: 5 % loss, 20 ms delay." |
| 6 | ping under loss | `h1-v10` → `h3-v40` | "RTT jumps by the added delay, and a few packets are lost." |
| 7 | netem clear | — | — |
| 8 | experiment table | newest `results/experiment_summary_<date-time>.csv` | "Experiment 2: loss 0, 2 and 5 %, three runs each, mean ± standard deviation, for IPv4 and IPv6." Read out one row. |

## Closing (30 s) — anyone

> "In summary: VLSM reaches 66–73 % utilisation versus 7–19 % for fixed-length, hierarchical allocation
> cuts inter-campus routes by about three quarters, and the generated network passes 100 % of the
> reachability tests in IPv4 and IPv6. Everything is reproducible from the README. Happy to take questions."

---

## Questions each person should be able to answer

**Affan**
- *Why largest first?* A big block needs a big aligned boundary; placing small ones first fragments the space.
- *250 hosts at 20 %?* 300 + 1 gateway + 2 = 303 → next power of two is 512 → /23.
- *Hierarchical vs flat VLSM?* Same utilisation (68 %), but flat scatters a campus's subnets so it can't be
  summarised: 39 routes vs 12.
- *How do you detect overlaps?* Sort by start address; a network only needs comparing with the following
  ones that start before it ends.
- *Why not 100 % utilisation?* Subnets are powers of two, and we add growth on purpose.

**Omer**
- *Why /64 for a 10-host LAN?* SLAAC needs a 64-bit interface ID; IPv6 space is not scarce.
- *Why nibble aligned?* Boundaries fall on hex digits, so the plan is readable and reverse DNS is clean.
- *Where does summarisation happen and why there?* On the ABR, with `area N range` — only ABRs create Type-3 LSAs.
- *What's the downside of summarising?* It hides failures: if one LAN behind R2 dies, others still see the
  /23 and send traffic that gets dropped at R2.
- *Why /30 on WAN links?* 2 usable addresses is all a point-to-point link needs (/31 would also work, RFC 3021).

**Asad**
- *Why containerlab instead of Packet Tracer?* The handout requires `.pcapng` traces and `tc netem`
  conditions; Packet Tracer can do neither. The tool still generates Packet Tracer configs.
- *How is the pass rate computed?* A pair passes if at least one reply returns; pass rate = passing pairs / all pairs.
- *Why does loss on WAN ports affect pairs differently?* A path over two WAN links passes netem twice.
- *Why hello 1 s / dead 4 s?* Faster convergence in the lab; the defaults are 10/40.
- *Is the test fair across runs?* Same topology, same pairs, netem reset between conditions, 3 runs each.

**Anyone: "Did you use AI?"** Answer honestly, the same as the disclosure in the report: what it was used
for and what you checked or changed yourselves.

---

## If something breaks

| Problem | Do this |
|---|---|
| Pings fail / no neighbours after a fresh deploy | FRR takes 1–2 min to finish starting (its watchdog restarts the daemons once). Wait 2 min, run `bash scripts/demo.sh check` again |
| `show ip ospf neighbor` is empty | lab lost its cables (WSL/laptop restarted): `sudo containerlab deploy -t output/small/containerlab/lab.clab.yml --reconfigure`, wait 2 min |
| WSL/Docker frozen | `wsl --shutdown` in PowerShell, reopen, redeploy (about 1 min); meanwhile Affan keeps going, Part 1 needs no lab |
| Nothing works | switch to the backup screenshots/recording and keep talking through them |
