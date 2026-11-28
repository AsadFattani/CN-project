r"""
IPv6 allocation: /48 -> nibble-aligned site blocks -> /64 subnets.

Why nibble aligned?  One hex digit = 4 bits = one "nibble". If every boundary
falls on a nibble (/48, /52, /56, /60, /64) you can READ the plan straight
from the address, e.g. with the default /56 per site:

    2001:db8:acad:0000::/56   infrastructure (WAN links)
    2001:db8:acad:0100::/56   site 1
    2001:db8:acad:0200::/56   site 2
                      ^^ site number      ^^ subnet number

  and inside site 1, VLAN 10 becomes   2001:db8:acad:110::/64
                                                     |\_ VLAN "10" read as hex digits
                                                     site 1
No growth calculation is needed: every LAN gets a /64 (2^64 addresses),
which is the standard size (SLAAC needs exactly /64).
"""
from __future__ import annotations

import ipaddress

from .models import IPv6Network, Organization


class IPv6AllocationError(RuntimeError):
    pass


def _nth_block(parent: IPv6Network, new_prefix: int, n: int) -> IPv6Network:
    count = 2 ** (new_prefix - parent.prefixlen)
    if not 0 <= n < count:
        raise IPv6AllocationError(f"{parent} only has {count} /{new_prefix} blocks (asked for #{n})")
    size = 2 ** (128 - new_prefix)
    return ipaddress.IPv6Network((int(parent.network_address) + n * size, new_prefix))


def allocate_ipv6(org: Organization) -> None:
    sp = org.ipv6_site_prefix
    max_sites = 2 ** (sp - 48) - 1          # block 0 is kept for infrastructure
    if len(org.sites) > max_sites:
        raise IPv6AllocationError(f"/{sp} per site allows only {max_sites} sites")

    org.infra_block6 = _nth_block(org.ipv6_prefix, sp, 0)
    for link in org.links:
        link.network6 = _nth_block(org.infra_block6, 64, link.index)

    per_site = 2 ** (64 - sp)
    for site in org.sites:
        site.block6 = _nth_block(org.ipv6_prefix, sp, site.index)
        used = set()
        for s in site.subnets:
            # readable id: VLAN 10 -> 0x10, VLAN 25 -> 0x25 (if it fits)
            vid = str(s.vlan)
            sid = int(vid, 16) if len(vid) <= (64 - sp) // 4 else None
            if sid is None or sid in used or sid >= per_site or sid == 0:
                sid = next(i for i in range(1, per_site) if i not in used)
            used.add(sid)
            s.network6 = _nth_block(site.block6, 64, sid)
