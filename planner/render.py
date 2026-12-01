"""
Turns a finished plan into files:

  <out>/plan.md, plan.csv, plan.json       addressing plan (report + CSV export)
  <out>/topology.mmd                       Mermaid diagram (paste in report / VS Code)
  <out>/packet-tracer/R1.txt, S1.txt ...   paste into the router/switch CLI in Packet Tracer
  <out>/packet-tracer/BUILD_SHEET.md       which cable goes where + PC settings
  <out>/containerlab/lab.clab.yml          containerlab topology (FRR routers + Linux hosts)
  <out>/containerlab/r1/frr.conf ...       FRR configs
"""
from __future__ import annotations

import csv
import ipaddress
import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from .models import Organization
from .summarize import site_summary
from .topology import lan_linux_if, links_of, next_hop

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates"

FRR_IMAGE = "quay.io/frrouting/frr:9.1.0"
HOST_IMAGE = "ghcr.io/hellt/network-multitool"


def _env() -> Environment:
    env = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR)),
                      undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True,
                      keep_trailing_newline=True)
    env.filters["mask"] = lambda n: str(ipaddress.ip_network(n).netmask)
    env.filters["wildcard"] = lambda n: str(ipaddress.ip_network(n).hostmask)
    env.filters["net"] = lambda n: str(ipaddress.ip_network(n).network_address)
    env.filters["dotted_area"] = lambda a: str(ipaddress.IPv4Address(int(a)))
    return env


def host_ip(net, family=4):
    """Address of the test host / PC in a subnet: gateway + 1 (.2 or ::2)."""
    return net[2]


# --------------------------------------------------------------------------
# context = everything the templates need, already worked out
# --------------------------------------------------------------------------
def site_context(org: Organization, site, routing: str, summarize: bool) -> dict:
    lans = []
    for pos, s in enumerate(site.subnets):
        lans.append({
            "name": s.name, "vlan": s.vlan, "hosts": s.hosts,
            "net": s.network, "prefix": s.network.prefixlen,
            "gw": s.gateway, "host": host_ip(s.network),
            "net6": s.network6, "gw6": s.gateway6, "host6": host_ip(s.network6, 6),
            "ios_if": f"GigabitEthernet0/0.{s.vlan}",
            "linux_if": lan_linux_if(pos),
            "switch_port": f"FastEthernet0/{pos + 1}",
            "node": f"h{site.index}-v{s.vlan}",
            "pc": f"PC-{site.index}-{s.name}",
        })

    wans = []
    for l in links_of(org, site):
        local_a = l.a is site
        peer = l.b if local_a else l.a
        wans.append({
            "label": l.label, "net": l.network, "net6": l.network6,
            "ip": l.a_ip if local_a else l.b_ip,
            "ip6": l.a_ip6 if local_a else l.b_ip6,
            "peer": peer.router, "peer_ip": l.b_ip if local_a else l.a_ip,
            "ios_if": l.a_ios_if if local_a else l.b_ios_if,
            "peer_ios_if": l.b_ios_if if local_a else l.a_ios_if,
            "linux_if": l.a_linux_if if local_a else l.b_linux_if,
        })

    sum4 = site_summary(org, site, 4)
    sum6 = site_summary(org, site, 6)

    static4, static6 = [], []
    if routing == "static":
        for other in org.sites:
            if other is site:
                continue
            _, nh4, nh6 = next_hop(org, site, other)
            if summarize:
                o4 = site_summary(org, other, 4)["recommended"]
                o6 = site_summary(org, other, 6)["recommended"]
            else:
                o4 = [str(s.network) for s in other.subnets]
                o6 = [str(s.network6) for s in other.subnets]
            static4 += [(p, nh4) for p in o4]
            static6 += [(p, nh6) for p in o6]
        # WAN links this router is not directly attached to
        for l in org.links:
            if site in (l.a, l.b):
                continue
            target = min((l.a, l.b), key=lambda x: _ring_distance(org, site, x))
            _, nh4, nh6 = next_hop(org, site, target)
            static4.append((str(l.network), nh4))
            static6.append((str(l.network6), nh6))

    return {
        "site": site, "router": site.router, "switch": site.switch,
        "hostname": site.router.lower(),
        "router_id": site.router_id, "area": site.ospf_area,
        "lans": lans, "wans": wans,
        "summaries4": sum4["recommended"] if summarize else [],
        "summaries6": sum6["recommended"] if summarize else [],
        "static4": static4, "static6": static6,
    }


def _ring_distance(org, a, b):
    n = len(org.sites)
    d = (b.index - a.index) % n
    return min(d, n - d)


def build_context(result: dict, routing: str = "ospf", summarize: bool = True) -> dict:
    org = result["org"]
    sites = [site_context(org, s, routing, summarize) for s in org.sites]
    return {
        "org": org, "sites": sites, "links": org.links,
        "routing": routing, "summarize": summarize,
        "strategy": result["strategy"], "util": result["utilization"],
        "routes_v4": result["routes_v4"], "routes_v6": result["routes_v6"],
        "summaries": result["summaries"], "errors": result["errors"],
        "lab_name": org.slug[:30].strip("-") or "lab",
        "frr_image": FRR_IMAGE, "host_image": HOST_IMAGE,
        "allocation_ms": result["allocation_ms"],
    }


# --------------------------------------------------------------------------
# writers
# --------------------------------------------------------------------------
def write_all(result: dict, out_dir: str | Path, routing: str = "ospf",
              summarize: bool = True, targets=("pt", "frr")) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    env = _env()
    ctx = build_context(result, routing, summarize)

    (out / "plan.md").write_text(env.get_template("plan.md.j2").render(**ctx), encoding="utf-8")
    (out / "topology.mmd").write_text(env.get_template("topology.mmd.j2").render(**ctx), encoding="utf-8")
    write_csv(result["org"], out / "plan.csv")
    write_json(result, out / "plan.json")

    if "pt" in targets:
        pt = out / "packet-tracer"
        pt.mkdir(exist_ok=True)
        for sc in ctx["sites"]:
            (pt / f"{sc['router']}.txt").write_text(
                env.get_template("ios_router.j2").render(s=sc, **ctx), encoding="utf-8")
            (pt / f"{sc['switch']}.txt").write_text(
                env.get_template("ios_switch.j2").render(s=sc, **ctx), encoding="utf-8")
        (pt / "BUILD_SHEET.md").write_text(
            env.get_template("pt_build_sheet.md.j2").render(**ctx), encoding="utf-8")

    if "frr" in targets:
        cl = out / "containerlab"
        cl.mkdir(exist_ok=True)
        (cl / "lab.clab.yml").write_text(env.get_template("clab.yml.j2").render(**ctx), encoding="utf-8")
        for sc in ctx["sites"]:
            rdir = cl / sc["hostname"]
            rdir.mkdir(exist_ok=True)
            (rdir / "frr.conf").write_text(
                env.get_template("frr.conf.j2").render(s=sc, **ctx), encoding="utf-8")
            (rdir / "vtysh.conf").write_text("service integrated-vtysh-config\n", encoding="utf-8")
            (rdir / "daemons").write_text(
                env.get_template("frr_daemons.j2").render(**ctx), encoding="utf-8")
        # machine-readable list of test hosts for scripts/labtool.py
        hosts = [{"node": l["node"], "site": sc["router"], "subnet": l["name"],
                  "ipv4": str(l["host"]), "ipv6": str(l["host6"]),
                  "gw4": str(l["gw"]), "gw6": str(l["gw6"])}
                 for sc in ctx["sites"] for l in sc["lans"]]
        routers = [{"node": sc["hostname"], "wan_ifs": [w["linux_if"] for w in sc["wans"]]}
                   for sc in ctx["sites"]]
        (cl / "lab_hosts.json").write_text(json.dumps(
            {"lab": ctx["lab_name"], "hosts": hosts, "routers": routers}, indent=2), encoding="utf-8")
    return out


def write_csv(org: Organization, path: Path) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["site", "router", "subnet", "vlan", "hosts_today", "growth_pct",
                    "hosts_with_growth", "ipv4_network", "mask", "prefix", "gateway",
                    "first_usable", "last_usable", "broadcast", "usable_hosts",
                    "ipv6_network", "ipv6_gateway"])
        for site in org.sites:
            for s in site.subnets:
                h = list(s.network.hosts())
                w.writerow([site.name, site.router, s.name, s.vlan, s.hosts, s.growth,
                            s.hosts_with_growth, s.network, s.network.netmask,
                            s.network.prefixlen, s.gateway, h[0], h[-1], s.broadcast,
                            s.network.num_addresses - 2, s.network6, s.gateway6])
        for l in org.links:
            w.writerow(["WAN", f"{l.a.router}-{l.b.router}", l.label, "", 2, 0, 2,
                        l.network, l.network.netmask, l.network.prefixlen, "",
                        l.a_ip, l.b_ip, l.network.broadcast_address,
                        l.network.num_addresses - 2, l.network6, ""])


def write_json(result: dict, path: Path) -> None:
    org = result["org"]
    data = {
        "organization": org.name, "strategy": result["strategy"],
        "ipv4_block": str(org.ipv4_block), "ipv6_prefix": str(org.ipv6_prefix),
        "sites": [{
            "name": s.name, "router": s.router,
            "block": str(s.block) if s.block else None, "block6": str(s.block6),
            "subnets": [{"name": x.name, "vlan": x.vlan, "hosts": x.hosts,
                         "ipv4": str(x.network), "gateway": str(x.gateway),
                         "ipv6": str(x.network6), "gateway6": str(x.gateway6)}
                        for x in s.subnets]} for s in org.sites],
        "links": [{"name": l.label, "ipv4": str(l.network), "ipv6": str(l.network6),
                   "a": f"{l.a.router} {l.a_ip}", "b": f"{l.b.router} {l.b_ip}"}
                  for l in org.links],
        "utilization": result["utilization"],
        "routes_v4": result["routes_v4"], "routes_v6": result["routes_v6"],
        "summaries": result["summaries"],
        "allocation_ms": round(result["allocation_ms"], 3),
        "errors": result["errors"],
    }
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
