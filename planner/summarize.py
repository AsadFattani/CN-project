"""
Route summarisation advice and route-count comparison.

For every site we work out:
  * exact_summaries - the smallest list of prefixes that covers the site's
                      subnets EXACTLY (ipaddress.collapse_addresses)
  * supernet        - the single smallest prefix covering all its subnets
  * safe            - True if that supernet does not also cover another
                      site's subnet or a WAN link (otherwise advertising it
                      would black-hole/steal someone else's traffic)
The number of prefixes a site advertises is 1 if the supernet is safe,
otherwise the number of exact summaries.

"Routes before/after" = how many OSPF routes each router learns about
OTHER sites' LANs, without vs. with summarisation.
"""
from __future__ import annotations

import ipaddress
from typing import List

from .models import Organization, Site


def _supernet(nets):
    nets = list(nets)
    candidate = nets[0]
    while not all(n.subnet_of(candidate) for n in nets):
        candidate = candidate.supernet()
    return candidate


def site_summary(org: Organization, site: Site, family: int = 4) -> dict:
    if family == 4:
        own = [s.network for s in site.subnets]
        others = [s.network for s in org.all_subnets if s.site_index != site.index]
        others += [l.network for l in org.links]
    else:
        own = [s.network6 for s in site.subnets]
        others = [s.network6 for s in org.all_subnets if s.site_index != site.index]
        others += [l.network6 for l in org.links]

    exact = list(ipaddress.collapse_addresses(own))
    # Prefer the block the site was GIVEN (IPv6 /56, or the IPv4 site block in
    # hierarchical mode): it also covers subnets the site adds later.
    # Otherwise fall back to the smallest supernet of its current subnets.
    if family == 6 and site.block6 is not None:
        sup = site.block6
    elif family == 4 and site.block is not None:
        sup = site.block
    else:
        sup = _supernet(own)
    clashes = [o for o in others if o.overlaps(sup)]
    safe = not clashes
    return {
        "site": site.name,
        "router": site.router,
        "family": f"IPv{family}",
        "subnets": len(own),
        "exact_summaries": [str(n) for n in exact],
        "supernet": str(sup),
        "supernet_safe": safe,
        "clashes_with": [str(c) for c in clashes],
        "advertised_prefixes": 1 if safe else len(exact),
        "recommended": [str(sup)] if safe else [str(n) for n in exact],
    }


def route_counts(org: Organization, family: int = 4) -> dict:
    """Average number of inter-site LAN routes a router learns."""
    summaries = {s.index: site_summary(org, s, family) for s in org.sites}
    per_router = []
    for site in org.sites:
        remote = [x for x in org.sites if x is not site]
        before = sum(len(x.subnets) for x in remote)
        after = sum(summaries[x.index]["advertised_prefixes"] for x in remote)
        per_router.append({"router": site.router, "before": before, "after": after})
    total_before = sum(r["before"] for r in per_router)
    total_after = sum(r["after"] for r in per_router)
    return {
        "family": f"IPv{family}",
        "per_router": per_router,
        "total_before": total_before,
        "total_after": total_after,
        "reduction_pct": round(100.0 * (total_before - total_after) / total_before, 1) if total_before else 0.0,
        "wan_routes_per_router": len(org.links),   # area 0 links are not summarised
    }


def all_summaries(org: Organization) -> List[dict]:
    out = []
    for fam in (4, 6):
        out += [site_summary(org, s, fam) for s in org.sites]
    return out
