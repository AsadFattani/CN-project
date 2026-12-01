# Live demo script (~11 minutes)

Every command is pre-loaded in `scripts/demo.sh`: it shows a command and runs it when you press Enter.
**Nobody types during the demo.** Each person drives the keyboard for their own part.

```bash
cd ~/cn-project && source .venv/bin/activate
bash scripts/demo.sh affan     # Part 1
bash scripts/demo.sh omer      # Part 2
bash scripts/demo.sh asad      # Part 3
```

---

## 30 minutes before

1. Start Ubuntu. Deploy the lab **now** (first deploy is slow):
   `cd ~/cn-project/output/small/containerlab && sudo containerlab deploy -t lab.clab.yml`, then `cd ~/cn-project`.
2. `bash scripts/demo.sh check`: 19 containers, 2 Full neighbours, 0 % loss, no leftover netem.
3. Make sure these exist (run them earlier if not, see EXPERIMENTS.md):
   `results/comparison.md`, `results/experiment_summary_*.csv`, `captures/ospfv2.pcapng`.
4. Open in advance: Wireshark with `captures/ospfv2.pcapng`, `results/utilization.png`, `results/routes.png`,
   the topology diagram.
5. Terminal font size up (Ctrl + scroll), dark text on light background is easiest on a projector.
6. Backup on a USB/phone: screenshots of every step and a screen recording of one full rehearsal.

---

## Opening (30 s) — anyone

> "Our project is an IPv4/IPv6 address planner. You give it a university's requirements — campuses,
> departments, host counts and growth — plus an IPv4 block and an IPv6 /48. It produces the complete
> addressing plan, checks it for overlaps, generates the router configurations, and we prove the plan
> works by deploying it as a real routed network and testing reachability. Three parts: the planner,
> the configurations and routing, and the live network."

Show the topology diagram for 10 seconds while saying this.

---

## Part 1 — Affan: the planner (3½ min) · `bash scripts/demo.sh affan`

| Step | On screen | Say (short) |
|---|---|---|
| 1 | the YAML file | "4 campuses, 15 departments. Each has a host count; growth defaults to 20 %, some override it. A /16 for IPv4, a /48 for IPv6, and one reserved /24 the tool must not touch." |
| 2 | `plan.py show` | "Sizing: hosts × growth, +1 gateway, +2 network/broadcast, round up to a power of two. Allocation is **largest first**, so every block lands on its boundary with no gaps. Point at: Student-WiFi 250 → 300 with growth → **/23**. Bottom line: **68 % utilisation, validation OK, a few milliseconds**." |
| 3 | fixed-length | "Same block, fixed-length: every subnet must be a /23, so utilisation drops to **14.8 %** and **8 258** addresses are wasted." |
| 4 | medium, fixed | "For the medium university fixed-length **does not even fit** in the /16 — it needs a /15. VLSM fits with room to spare." |
| 5 | comparison table | "Experiment 1: three organisations × three strategies, allocation time averaged over **30 runs**. VLSM stays at 66–73 %, fixed-length 7–19 %." |
| 6 | audit | "The overlap detector also checks plans typed by hand: it finds the overlap, the duplicate, the subnet nested inside another, and the invalid prefix — **5 problems**." |
| 7 | tests | "14 automated tests check every subnet is big enough, aligned, inside the block and non-overlapping." |

Hand-off: *"So that's the plan. Omer will show how it becomes router configuration."*

---

## Part 2 — Omer: IPv6, configs, routing (3½ min) · `bash scripts/demo.sh omer`

| Step | On screen | Say |
|---|---|---|
| 1 | `frr.conf` top | "Every interface address comes straight from the plan. IPv6 is **nibble aligned**: /48 → /56 per campus → /64 per VLAN, so campus 1 VLAN 10 is `2001:db8:acad:110::/64` — in `110`, the 1 is the campus and 10 is the VLAN. You can read the plan from the address." |
| 2 | `router ospf` | "OSPF multi-area: WAN ring is area 0, each campus is its own area, so each campus router is an ABR. `area 1 range 10.10.0.0/22` advertises the **whole campus as one route**." |
| 3 | IOS `R1.txt` | "The same plan is also generated as Cisco IOS for Packet Tracer — router-on-a-stick sub-interfaces and DHCP pools." |
| 4 | `show ip ospf neighbor` | "Two neighbours, both Full — the ring is up." |
| 5 | `show ip route ospf` | "R1 sees **one O IA route per remote campus**: 10.10.4.0/22, 10.10.8.0/23, 10.10.10.0/23 — 3 routes instead of 11." |
| 6 | `show ipv6 route ospf6` | "Same for IPv6: one /56 per campus." |
| 7 | summary LSAs | "These are the Type-3 summary LSAs the ABRs create." |
| 8 | `labtool routes` | "Measured over all routers: inter-campus routes **45 → 12, a 73 % reduction**, matching the tool's prediction." |
| 9 | **Wireshark** `ospfv2.pcapng` | Click an LS Update → expand → Summary LSA. "Here is the same summary on the wire: LSA type 3, link-state ID 10.10.8.0, mask /23." |

Hand-off: *"Now Asad will show the network actually carries traffic."*

---

## Part 3 — Asad: the live network (3½ min) · `bash scripts/demo.sh asad`

| Step | On screen | Say |
|---|---|---|
| 1 | `containerlab inspect` | "This is the generated network running in containerlab: 4 FRR routers and one host per department — 15 hosts." |
| 2 | ping v4 + v6 | "A Student-WiFi host on Main Campus pinging the Business School, over IPv4 and IPv6." |
| 3 | traceroute | "Traceroute crosses R1 → R2 or R4 → R3. Two paths of equal cost on the ring, so OSPF can use either." |
| 4 | ping matrix | "Every host pings every other host, both IP versions: 420 tests. **Reachability pass rate 100 %.**" (only say 100 % if your run shows it) |
| 5 | netem on + `tc qdisc show` | "Impairments are applied with `tc netem` on the router links, as the handout requires: 5 % loss, 20 ms delay." |
| 6 | ping under loss | "RTT jumps by the added delay, and a few packets are lost." |
| 7 | netem clear | — |
| 8 | experiment table | "Experiment 2: loss 0, 2 and 5 %, three runs each, mean ± standard deviation, for IPv4 and IPv6." Read out one row. |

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
| Pings fail after a fresh deploy | wait 20 s (OSPF), run again |
| WSL/Docker frozen | `wsl --shutdown` in PowerShell, reopen, redeploy (about 1 min); meanwhile Affan keeps going, Part 1 needs no lab |
| Nothing works | switch to the backup screenshots/recording and keep talking through them |
