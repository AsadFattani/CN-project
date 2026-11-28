# Team roadmap — Project 16

## Where we are

| Done (starter kit) | Still to do (by the team) |
|---|---|
| Planner tool: VLSM, IPv6, overlap checks, summarisation, IOS + FRR config generation | **Read and understand every file you own** (viva!) |
| 3 sample universities, Experiment 1 results + charts in `results/` | Build the small university in Packet Tracer, save the `.pkt` |
| 14 unit tests passing | Install WSL2 + containerlab, deploy, run Experiments 2–3 |
| Guides: LAB_SETUP, PACKET_TRACER, EXPERIMENTS | Captures + annotated screenshots |
| | Report (6–10 pages), diagram, slides, AI-use disclosure |

## Who does what (matches the proposal)

**Affan — IPv4 VLSM, utilisation, overlap detection**
- Own: `planner/ipv4.py`, `planner/validate.py`, `compare.py`, tests in `TestAllocator`/`TestValidation`.
- Do: hand-check the small plan against your own pen-and-paper VLSM (great report figure: "tool = manual").
- Do: run `compare.py`, write the Experiment 1 section of the report (utilisation, waste, "FLSM does not fit").
- Do: try `plan.py audit` on a deliberately broken plan — report section "overlap detection correctness".

**Omer — IPv6, config templates, routing**
- Own: `planner/ipv6.py`, `planner/summarize.py`, everything in `templates/`.
- Do: build the small university in Packet Tracer using `output/small/packet-tracer/` (docs/PACKET_TRACER.md).
- Do: screenshots of `show ip route`, `show ipv6 route`, `show ip ospf database` (summary LSAs).
- Do: explain in the report why IPv6 is nibble aligned and why every LAN is a /64.

**Asad — integration, simulation, evaluation**
- Own: `plan.py`, `planner/render.py`, `planner/topology.py`, `scripts/labtool.py`.
- Do: WSL2 + Docker + containerlab setup (docs/LAB_SETUP.md); first deployment.
- Do: Experiments 2 and 3 + all captures (docs/EXPERIMENTS.md); fill the experiment tables.
- Do: architecture diagram (from `topology.mmd` or the Packet Tracer canvas).

**Everyone**: README versions, report, slides, rehearsal of the live demo.

## Suggested order of work

1. **Everyone, first sitting (2 h)**: install Python deps, run `python plan.py show examples/university_small.yaml`,
   `python -m unittest discover -s tests -v`, open `output/small/plan.md`. Put the folder in a private GitHub repo.
2. **Parallel**: Omer → Packet Tracer build · Asad → WSL/containerlab install · Affan → manual VLSM check + Experiment 1 write-up.
3. **Together**: first containerlab deployment, ping matrix at 0 % loss must be 100 % before anything else.
4. Experiments 2 + 3 (3 conditions × 3 runs), captures, screenshots.
5. Report + slides; dry-run the live demo twice.

## Deliverable checklist (handout section C)

| # | Deliverable | Evidence / file |
|---|---|---|
| C.1 | Proposal | done |
| C.2 | Architecture diagram with addressing | `topology.mmd` → PNG, or Packet Tracer screenshot + `plan.md` tables |
| C.3 | Working POC, live demo | `plan.py generate …` live, then Packet Tracer pings / containerlab ping matrix |
| C.4 | `.pcapng` per key protocol + annotated screenshots | `captures/` — ICMP, ICMPv6/NDP, traceroute, OSPFv2 summary LSA, OSPFv3 |
| C.5 | Metric × 3 conditions × 3 runs, mean ± spread | `results/experiment_summary_*.csv` (loss 0/2/5 %), `results/comparison.csv` (30 timing runs) |
| C.6 | Report (6–10 pp) + README | README.md is ready; report outline below |
| C.7 | AI-use disclosure | section in report + README |
| A | ≥2 routers, ≥3 subnets, routing tables, one traceroute, netem on router links | 4 routers / 15 LANs; `labtool.py routes`, `trace`, `netem` |

## Report outline (6–10 pages)

1. Introduction and objectives (½ p)
2. Background: CIDR, VLSM, route summarisation, IPv6 /48–/56–/64, OSPF areas (1 p)
3. Design: input format, allocation algorithm (largest-first, first-fit, two-level), IPv6 scheme,
   topology (ring, router-on-a-stick, OSPF multi-area), config generation (1½ p, include the diagram)
4. Implementation: modules, validation, tests (1 p)
5. Evaluation: Exp 1 (table + utilisation chart), Exp 2 (loss table with mean ± sd), Exp 3 (routes
   before/after from real routing tables), captures with annotation (2–3 p)
6. Discussion: hierarchical vs flat trade-off (same utilisation, 3–4× fewer routes, but site blocks
   keep spare space); summarisation hides failures; Packet Tracer limits (½–1 p)
7. Conclusion, AI-use disclosure, references (Kurose & Ross §4.3.2, §4.3.4; RFC 4632 CIDR; RFC 6177 /48 /56)

## Questions to be ready for in the viva

- Why largest-first? (smaller blocks would break alignment and leave gaps the big ones can't use)
- How did you size a subnet for 250 hosts with 20 % growth? (300 + 1 gateway + 2 → 303 → /23)
- Why do hierarchical and flat VLSM have the same utilisation but different route counts?
- Why can't the Main Campus be summarised in the flat plan?
- What does `area 1 range 10.10.0.0 255.255.252.0` do, and on which router type does it work? (ABR)
- Why /64 for every IPv6 LAN even with 10 hosts? (SLAAC needs a 64-bit interface ID; space is not scarce)
- Why /30 for WAN links — and what about /31?
- What happens to traffic for a dead LAN when the site is summarised? (Experiment 4)
- What would you change for a real university? (DHCP relay, management VLAN, redundancy, NAT to the Internet)
