"""
IPv4 allocation: VLSM (largest-first) and fixed-length subnetting (FLSM).

Three strategies are implemented so we can COMPARE them in the report:

  hierarchical  VLSM in two levels. First every site gets one power-of-two
                block (largest site first), then the site's departments are
                carved out of that block (largest first). Because each site
                lives in one block, every site can be advertised as ONE
                summary route.  <-- default, this is what we deploy

  flat          Plain VLSM across the whole organisation: all subnets sorted
                largest-first and packed into the block. Uses the fewest
                addresses, but a site's subnets may be scattered, so
                summarisation is worse.

  fixed         Classic fixed-length subnetting (FLSM): every subnet (and
                every WAN link) gets the SAME mask, big enough for the
                largest department. Baseline for the "VLSM vs fixed" table.
"""
from __future__ import annotations

import ipaddress
from typing import Dict, Hashable, Iterable, List, Sequence, Tuple

from .models import IPv4Network, Organization

STRATEGIES = ("hierarchical", "flat", "fixed")


class AllocationError(RuntimeError):
    """The requested subnets do not fit in the given block."""


def prefix_for(addresses: int) -> int:
    """Smallest prefix length whose block has >= `addresses` addresses."""
    return 32 - (max(addresses, 1) - 1).bit_length()


def _free_space(parent: IPv4Network, reserved: Iterable[IPv4Network]) -> List[IPv4Network]:
    """Start with the whole parent block, then cut out reserved networks."""
    free = [parent]
    for r in reserved:
        new_free = []
        for f in free:
            if not f.overlaps(r):
                new_free.append(f)
            elif f.subnet_of(r):
                continue                         # completely reserved
            else:
                new_free.extend(f.address_exclude(r))
        free = new_free
    return sorted(free)


def allocate(parent: IPv4Network,
             requests: Sequence[Tuple[Hashable, int]],
             reserved: Iterable[IPv4Network] = ()) -> Dict[Hashable, IPv4Network]:
    """
    Core VLSM routine.

    requests = [(key, prefixlen), ...]
    Requests are served LARGEST FIRST (smallest prefix length first).
    Each one goes into the LOWEST-ADDRESS free block that can hold it
    (first fit) - exactly how VLSM is done by hand in class. Splitting a
    free block always leaves aligned power-of-two pieces, so every subnet
    lands on a valid boundary and no space is lost between subnets.
    """
    free = _free_space(parent, reserved)
    order = sorted(range(len(requests)), key=lambda i: (requests[i][1], i))
    result: Dict[Hashable, IPv4Network] = {}
    for i in order:
        key, plen = requests[i]
        if plen < parent.prefixlen:
            raise AllocationError(f"{key} needs a /{plen}, bigger than the whole block {parent}")
        candidates = [f for f in free if f.prefixlen <= plen]
        if not candidates:
            raise AllocationError(f"no room left in {parent} for {key} (/{plen})")
        best = candidates[0]                     # free list is sorted by address
        chosen = next(best.subnets(new_prefix=plen))
        free.remove(best)
        if best != chosen:
            free.extend(best.address_exclude(chosen))
        free.sort()
        result[key] = chosen
    return result


# --------------------------------------------------------------------------
# strategies
# --------------------------------------------------------------------------
def _wan_requests(org: Organization):
    return [(("link", l.index), org.wan_prefix) for l in org.links]


def plan_hierarchical(org: Organization) -> None:
    # level 1: one block per site + one "infrastructure" block for WAN links
    top_requests = []
    for site in org.sites:
        total = sum(2 ** (32 - s.prefixlen_needed) for s in site.subnets)
        top_requests.append((("site", site.index), prefix_for(total)))
    if org.links:
        infra_total = len(org.links) * 2 ** (32 - org.wan_prefix)
        top_requests.append((("infra", 0), prefix_for(infra_total)))
    top = allocate(org.ipv4_block, top_requests, org.reserved)

    # level 2: departments inside their site block
    for site in org.sites:
        site.block = top[("site", site.index)]
        reqs = [((site.index, s.vlan), s.prefixlen_needed) for s in site.subnets]
        got = allocate(site.block, reqs)
        for s in site.subnets:
            s.network = got[(site.index, s.vlan)]

    if org.links:
        org.infra_block = top[("infra", 0)]
        got = allocate(org.infra_block, _wan_requests(org))
        for l in org.links:
            l.network = got[("link", l.index)]


def plan_flat(org: Organization) -> None:
    reqs = [((s.site_index, s.vlan), s.prefixlen_needed) for s in org.all_subnets]
    reqs += _wan_requests(org)
    got = allocate(org.ipv4_block, reqs, org.reserved)
    for s in org.all_subnets:
        s.network = got[(s.site_index, s.vlan)]
    for l in org.links:
        l.network = got[("link", l.index)]
    for site in org.sites:
        site.block = None


def plan_fixed(org: Organization) -> None:
    plen = min(s.prefixlen_needed for s in org.all_subnets)   # size of the biggest dept
    reqs = [((s.site_index, s.vlan), plen) for s in org.all_subnets]
    reqs += [(("link", l.index), plen) for l in org.links]     # FLSM: links get it too
    need = len(reqs) * 2 ** (32 - plen)
    free = sum(n.num_addresses for n in _free_space(org.ipv4_block, org.reserved))
    if need > free:
        raise AllocationError(
            f"fixed-length subnetting needs {len(reqs)} x /{plen} = {need} addresses "
            f"(at least a /{prefix_for(need)}), but {org.ipv4_block} only has {free} free")
    got = allocate(org.ipv4_block, reqs, org.reserved)
    for s in org.all_subnets:
        s.network = got[(s.site_index, s.vlan)]
    for l in org.links:
        l.network = got[("link", l.index)]
    for site in org.sites:
        site.block = None


def allocate_ipv4(org: Organization, strategy: str = "hierarchical") -> None:
    if strategy == "hierarchical":
        plan_hierarchical(org)
    elif strategy == "flat":
        plan_flat(org)
    elif strategy == "fixed":
        plan_fixed(org)
    else:
        raise ValueError(f"unknown strategy {strategy}; choose from {STRATEGIES}")


# --------------------------------------------------------------------------
# metrics
# --------------------------------------------------------------------------
def _usable(net: IPv4Network) -> int:
    if net.prefixlen >= 31:
        return net.num_addresses          # /31 point-to-point: both usable (RFC 3021)
    return net.num_addresses - 2


def utilization(org: Organization) -> dict:
    """
    utilization %  = usable addresses NEEDED / usable addresses ALLOCATED * 100
    wasted         = allocated usable - needed usable
    'needed' = hosts with growth + 1 gateway per subnet, 2 per WAN link.
    """
    needed = sum(s.usable_needed for s in org.all_subnets) + 2 * len(org.links)
    needed_today = sum(s.hosts + 1 for s in org.all_subnets) + 2 * len(org.links)
    nets = [s.network for s in org.all_subnets] + [l.network for l in org.links]
    allocated = sum(_usable(n) for n in nets)
    total_addresses = sum(n.num_addresses for n in nets)
    span_end = max(int(n.broadcast_address) for n in nets)
    span = span_end - int(org.ipv4_block.network_address) + 1
    # hierarchical only: addresses set aside in site blocks but not given to any
    # subnet yet (free for that site to grow into - NOT wasted inside subnets)
    site_slack = 0
    if all(site.block is not None for site in org.sites):
        site_slack = sum(site.block.num_addresses for site in org.sites) \
            - sum(s.network.num_addresses for s in org.all_subnets)
    return {
        "subnets": len(org.all_subnets),
        "wan_links": len(org.links),
        "usable_needed": needed,
        "usable_needed_today": needed_today,
        "usable_allocated": allocated,
        "addresses_allocated": total_addresses,
        "wasted": allocated - needed,
        "utilization_pct": round(100.0 * needed / allocated, 2),
        "utilization_today_pct": round(100.0 * needed_today / allocated, 2),
        "block_size": org.ipv4_block.num_addresses,
        "block_span_used": span,
        "block_used_pct": round(100.0 * total_addresses / org.ipv4_block.num_addresses, 2),
        "site_block_slack": site_slack,
    }
