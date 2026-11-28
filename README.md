# IPv4/IPv6 Address Planner — VLSM Allocation with Simulator-Verified Configurations

**CS3001 Computer Networks — Fall 2026 — Project 16**
Muhammad Affan Rasheed (24K-0579) · Omer Shahid (24K-0855) · Asad Imran (24K-0721)

A Python tool that takes a university's requirements (sites, departments, host counts, growth %),
an IPv4 block and an IPv6 /48, and produces:

- a **VLSM addressing plan** (largest-first, hierarchical so every site summarises to one route)
- **nibble-aligned IPv6** (/48 → /56 per site → /64 per VLAN, e.g. site 1 VLAN 10 = `2001:db8:acad:110::/64`)
- **overlap / correctness validation** (also usable on hand-made plans: `plan.py audit`)
- **route-summarisation advice** and route counts before/after
- ready-to-paste **Cisco IOS configs for Packet Tracer** (router-on-a-stick, OSPFv2 + OSPFv3, DHCP)
- **FRRouting configs + a containerlab topology** for the measured experiments
- a **comparison against fixed-length subnetting** (utilisation, waste, routes, time)

```
CN project/
├── plan.py                  ← main command (generate / show / audit)
├── compare.py               ← Experiment 1: VLSM vs fixed-length (no simulator needed)
├── planner/                 ← the tool itself
│   ├── loader.py            input YAML + input checks
│   ├── ipv4.py              VLSM / fixed-length allocation + utilisation    (Affan)
│   ├── validate.py          overlap detection, plan validation, audit       (Affan)
│   ├── ipv6.py              /48 → /56 → /64 allocation                     (Omer)
│   ├── summarize.py         summarisation advice, route counts             (Omer)
│   ├── topology.py          ring of site routers, interface names          (Asad)
│   └── render.py            writes configs/CSV/Markdown via Jinja2         (Asad)
├── templates/               Jinja2 templates (IOS router/switch, FRR, containerlab, report)
├── examples/                3 sample universities (small = 4 sites/15 subnets) + bad plan for audit
├── scripts/labtool.py       ← Experiments 2–3 in containerlab: ping matrix, routes, netem, capture
├── tests/                   unit tests (allocation correctness, overlap detection)
└── docs/                    step-by-step guides (start here if you only know Packet Tracer)
```

## Quick start (works on Windows, macOS or Linux — only Python needed)

```bash
pip install -r requirements.txt
python plan.py show examples/university_small.yaml                    # print the plan
python plan.py generate examples/university_small.yaml -o output/small # write everything
python -m unittest discover -s tests -v                               # 14 correctness tests
python compare.py                                                     # VLSM vs fixed -> results/
```

`output/small/` then contains:

| File | Use it for |
|---|---|
| `plan.md`, `plan.csv`, `plan.json` | addressing table for the report (CSV opens in Excel) |
| `topology.mmd` | topology diagram — paste into <https://mermaid.live> |
| `packet-tracer/R1.txt … S4.txt` | paste into each device's CLI in Packet Tracer |
| `packet-tracer/BUILD_SHEET.md` | which devices, which cable into which port, expected PC addresses |
| `containerlab/lab.clab.yml` + `r*/frr.conf` | the same network as Linux containers for measurements |

Useful options:

```bash
python plan.py generate FILE -o DIR --strategy flat|fixed|hierarchical   # allocation method
python plan.py generate FILE -o DIR --routing static                     # static routes instead of OSPF
python plan.py generate FILE -o DIR --no-summary                         # turn summarisation off
python plan.py audit examples/audit_bad_plan.csv                         # find overlaps in any plan
```

## Input format

```yaml
organization: Sample University (small)
ipv4_block: 10.10.0.0/16          # private block
ipv6_prefix: 2001:db8:acad::/48
ipv6_site_prefix: 56              # 52, 56 or 60 (nibble aligned)
wan_prefix: 30                    # router-to-router links
default_growth: 20                # percent
reserved: [10.10.255.0/24]        # optional: never allocate these
sites:
  - name: Main Campus
    growth: 20                    # optional per-site override
    subnets:
      - { name: Student-WiFi, hosts: 250, vlan: 10 }
      - { name: CS-Labs, hosts: 120, vlan: 20, growth: 30 }   # optional per-subnet override
```

Sizing rule: `hosts_needed = ceil(hosts × (1 + growth/100))`, plus 1 for the gateway, plus 2
(network + broadcast) → rounded up to the next power of two.

## Reproducing the experiments

| # | What | Where | Command |
|---|---|---|---|
| 1 | Utilisation & waste, VLSM vs fixed; allocation time (30 runs) | any PC | `python compare.py` |
| 2 | Reachability pass rate + RTT, IPv4/IPv6, at 0 / 2 / 5 % loss, 3 runs each | WSL2 + containerlab | `sudo python3 scripts/labtool.py sweep output/small/containerlab --loss 0 2 5 --runs 3` |
| 3 | Routes in the real routing tables with vs without summarisation | WSL2 + containerlab | `labtool.py routes …` on a summarised and a `--no-summary` deployment |
| 4 | Packet captures (ICMP, ICMPv6/NDP, OSPF Type-3 summary LSA, OSPFv3) | WSL2 + containerlab | `labtool.py capture …` |

Full procedures: **[docs/LAB_SETUP.md](docs/LAB_SETUP.md)** (one-time install) and
**[docs/EXPERIMENTS.md](docs/EXPERIMENTS.md)** (every measurement and capture, step by step).
Packet Tracer build: **[docs/PACKET_TRACER.md](docs/PACKET_TRACER.md)**.
Who does what, deliverable checklist, report outline and viva questions: **[docs/ROADMAP.md](docs/ROADMAP.md)**.

Target environment: Python 3.10+, Jinja2 3.1, PyYAML 6, FRRouting 9.1 container image, containerlab on
Ubuntu 24.04 (WSL2), Packet Tracer 9.0. *(Team: once you have deployed it yourselves, replace this line
with the exact versions you used — the handout's reproducibility requirement.)*

## Design decisions (short version — details in the report)

- **Hierarchical VLSM** instead of flat VLSM: same utilisation, but each site gets one block, so OSPF
  `area N range` turns 11 remote LAN routes into 3 per router (45 → 12 for the small university).
- **Ring of 4 site routers**: each router needs exactly 2 WAN ports, which fits a Packet Tracer 2911
  (Gi0/0 trunk, Gi0/1 + Gi0/2 WAN), and gives two paths so OSPF has something to choose.
- **OSPF multi-area**: WAN links = area 0, site *N* LANs = area *N*; each site router is an ABR and
  summarises its own site.
- **Two environments, one plan**: Packet Tracer for the visual build and live demo; FRR in containerlab
  because the handout needs `.pcapng` traces and `tc netem` conditions, which Packet Tracer cannot do.

## AI-use disclosure

Parts of this repository (code skeleton, templates and documentation) were drafted with the help of an
AI assistant (Claude, Anthropic) and then reviewed, tested and modified by the team. See the report's
AI-use section for details. *(Team: keep this accurate and update it as you change things.)*
