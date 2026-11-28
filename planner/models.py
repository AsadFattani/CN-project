"""
Data classes used everywhere in the planner.

Think of these as the "rows" of the addressing table:
  Organization  -> the whole input file (one university / company)
  Site          -> one campus / branch, gets ONE router
  Subnet        -> one department / VLAN inside a site
  Link          -> one point-to-point WAN link between two site routers
"""
from __future__ import annotations

import ipaddress
from dataclasses import dataclass, field
from typing import List, Optional

IPv4Network = ipaddress.IPv4Network
IPv6Network = ipaddress.IPv6Network


@dataclass(eq=False)
class Subnet:
    site_index: int            # 1-based site number (1 = first site in the YAML)
    name: str                  # e.g. "CS-Labs"
    vlan: int                  # VLAN id, also used for router sub-interface number
    hosts: int                 # hosts the department has TODAY
    growth: float              # growth percentage, e.g. 20 means +20 %

    # ---- filled in by the allocator ----
    network: Optional[IPv4Network] = None
    network6: Optional[IPv6Network] = None

    @property
    def hosts_with_growth(self) -> int:
        """Hosts we must support, after adding growth (rounded up)."""
        # exact fractions: 180 * 1.1 in floating point is 198.00000000000003,
        # which would wrongly round UP to 199
        from fractions import Fraction
        from math import ceil
        return ceil(self.hosts * (1 + Fraction(str(self.growth)) / 100))

    @property
    def usable_needed(self) -> int:
        """Usable addresses needed = hosts (with growth) + 1 for the gateway."""
        return self.hosts_with_growth + 1

    @property
    def prefixlen_needed(self) -> int:
        """Smallest IPv4 subnet that fits usable_needed (+2 for network & broadcast)."""
        total = self.usable_needed + 2
        bits = (total - 1).bit_length()          # ceil(log2(total))
        return 32 - bits

    @property
    def gateway(self):
        return next(self.network.hosts()) if self.network else None

    @property
    def gateway6(self):
        return self.network6[1] if self.network6 else None

    @property
    def usable_range(self) -> str:
        if not self.network:
            return ""
        hosts = list(self.network.hosts())
        return f"{hosts[0]} - {hosts[-1]}"

    @property
    def broadcast(self):
        return self.network.broadcast_address if self.network else None

    @property
    def label(self) -> str:
        return f"S{self.site_index}-{self.name}"


@dataclass(eq=False)
class Site:
    index: int
    name: str
    subnets: List[Subnet] = field(default_factory=list)
    block: Optional[IPv4Network] = None      # IPv4 summary block (hierarchical only)
    block6: Optional[IPv6Network] = None     # IPv6 /56 (or other nibble size) for the site

    @property
    def router(self) -> str:
        return f"R{self.index}"

    @property
    def switch(self) -> str:
        return f"S{self.index}"

    @property
    def router_id(self) -> str:
        # 1.1.1.1, 2.2.2.2, ... easy to recognise in "show ip ospf neighbor"
        n = self.index if self.index < 256 else 255
        return f"{n}.{n}.{n}.{n}"

    @property
    def ospf_area(self) -> int:
        return self.index                      # backbone (area 0) = WAN links


@dataclass(eq=False)
class Link:
    index: int
    a: Site
    b: Site
    network: Optional[IPv4Network] = None
    network6: Optional[IPv6Network] = None
    # interface names filled in by the topology builder
    a_ios_if: str = ""
    b_ios_if: str = ""
    a_linux_if: str = ""
    b_linux_if: str = ""

    @property
    def a_ip(self):
        return list(self.network.hosts())[0]

    @property
    def b_ip(self):
        return list(self.network.hosts())[1]

    @property
    def a_ip6(self):
        return self.network6[1]

    @property
    def b_ip6(self):
        return self.network6[2]

    @property
    def label(self) -> str:
        return f"WAN-{self.a.router}-{self.b.router}"


@dataclass(eq=False)
class Organization:
    name: str
    ipv4_block: IPv4Network
    ipv6_prefix: IPv6Network
    sites: List[Site]
    default_growth: float = 20.0
    wan_prefix: int = 30
    ipv6_site_prefix: int = 56
    reserved: List[IPv4Network] = field(default_factory=list)
    links: List[Link] = field(default_factory=list)
    infra_block: Optional[IPv4Network] = None
    infra_block6: Optional[IPv6Network] = None

    @property
    def all_subnets(self) -> List[Subnet]:
        return [s for site in self.sites for s in site.subnets]

    @property
    def slug(self) -> str:
        import re
        return re.sub(r"[^a-z0-9]+", "-", self.name.lower()).strip("-")
