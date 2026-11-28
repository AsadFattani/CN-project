"""
Builds the router-to-router (WAN) links and decides interface names.

Topology = RING:  R1 - R2 - R3 - R4 - back to R1
  * every router has exactly two WAN ports -> fits a Packet Tracer 2911
    (Gi0/0 = trunk to the site switch, Gi0/1 and Gi0/2 = WAN)
  * a ring has two paths between any pair, so OSPF has something to do
    and traceroute shows more than one hop.
"""
from __future__ import annotations

from typing import List, Tuple

from .models import Link, Organization, Site


def build_links(org: Organization) -> List[Link]:
    n = len(org.sites)
    pairs: List[Tuple[Site, Site]] = []
    if n == 2:
        pairs.append((org.sites[0], org.sites[1]))
    else:
        for i in range(n):
            pairs.append((org.sites[i], org.sites[(i + 1) % n]))

    links = []
    for k, (a, b) in enumerate(pairs, start=1):
        link = Link(index=k, a=a, b=b)
        # Packet Tracer (Cisco IOS) names
        link.a_ios_if = "GigabitEthernet0/1"
        link.b_ios_if = "GigabitEthernet0/2"
        # Linux / FRR names: LAN ports first (eth1..ethK), then the WAN ports
        link.a_linux_if = f"eth{len(a.subnets) + 1}"
        link.b_linux_if = f"eth{len(b.subnets) + 2}"
        links.append(link)
    org.links = links
    return links


def lan_linux_if(subnet_position: int) -> str:
    """LAN interface on the FRR router for the N-th subnet (0-based) of a site."""
    return f"eth{subnet_position + 1}"


def links_of(org: Organization, site: Site) -> List[Link]:
    return [l for l in org.links if site in (l.a, l.b)]


def next_hop(org: Organization, src: Site, dst: Site):
    """
    For STATIC routing: which neighbour should `src` send traffic to so it
    reaches `dst` over the shortest way round the ring?
    Returns (link, next_hop_ipv4, next_hop_ipv6).
    """
    n = len(org.sites)
    if n == 2:
        link = org.links[0]
    else:
        fwd = (dst.index - src.index) % n
        go_forward = fwd <= n - fwd
        neighbour_index = (src.index % n) + 1 if go_forward else ((src.index - 2) % n) + 1
        neighbour = org.sites[neighbour_index - 1]
        link = next(l for l in org.links if {l.a, l.b} == {src, neighbour})
    if link.a is src:
        return link, link.b_ip, link.b_ip6
    return link, link.a_ip, link.a_ip6
