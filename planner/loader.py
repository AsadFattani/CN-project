"""
Reads the organisation requirements file (YAML) and checks it makes sense
BEFORE we try to allocate anything.
"""
from __future__ import annotations

import ipaddress
from pathlib import Path

import yaml

from .models import Organization, Site, Subnet


class InputError(ValueError):
    """Raised when the YAML file is wrong (bad prefix, missing field, ...)."""


def load_org(path: str | Path) -> Organization:
    with open(path, "r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return org_from_dict(data)


def org_from_dict(data: dict) -> Organization:
    for key in ("organization", "ipv4_block", "ipv6_prefix", "sites"):
        if key not in data:
            raise InputError(f"missing required key '{key}'")

    try:
        v4 = ipaddress.IPv4Network(data["ipv4_block"], strict=True)
    except ValueError as exc:
        raise InputError(f"ipv4_block: {exc}") from exc
    try:
        v6 = ipaddress.IPv6Network(data["ipv6_prefix"], strict=True)
    except ValueError as exc:
        raise InputError(f"ipv6_prefix: {exc}") from exc

    if not v4.is_private:
        raise InputError(f"ipv4_block {v4} is not a private (RFC 1918) block")
    if v6.prefixlen != 48:
        raise InputError(f"ipv6_prefix must be a /48 (got /{v6.prefixlen})")

    site_prefix6 = int(data.get("ipv6_site_prefix", 56))
    if site_prefix6 % 4 or not 48 < site_prefix6 < 64:
        raise InputError("ipv6_site_prefix must be nibble aligned: 52, 56 or 60")

    wan_prefix = int(data.get("wan_prefix", 30))
    if wan_prefix not in (30, 31):
        raise InputError("wan_prefix must be 30 or 31")

    default_growth = float(data.get("default_growth", 20))

    reserved = []
    for r in data.get("reserved", []) or []:
        net = ipaddress.IPv4Network(r, strict=True)
        if not net.subnet_of(v4):
            raise InputError(f"reserved network {net} is not inside {v4}")
        reserved.append(net)

    sites = []
    if len(data["sites"]) < 2:
        raise InputError("need at least 2 sites")
    for i, s in enumerate(data["sites"], start=1):
        site = Site(index=i, name=s["name"])
        site_growth = float(s.get("growth", default_growth))
        if not s.get("subnets"):
            raise InputError(f"site '{site.name}' has no subnets")
        used_vlans = set()
        for j, sub in enumerate(s["subnets"], start=1):
            vlan = int(sub.get("vlan", j * 10))
            if vlan in used_vlans:
                raise InputError(f"site '{site.name}': duplicate VLAN {vlan}")
            if not 1 < vlan < 4095:
                raise InputError(f"VLAN {vlan} out of range 2-4094")
            used_vlans.add(vlan)
            hosts = int(sub["hosts"])
            if hosts < 1:
                raise InputError(f"{sub['name']}: hosts must be >= 1")
            site.subnets.append(Subnet(
                site_index=i,
                name=str(sub["name"]).replace(" ", "-"),
                vlan=vlan,
                hosts=hosts,
                growth=float(sub.get("growth", site_growth)),
            ))
        sites.append(site)

    return Organization(
        name=data["organization"],
        ipv4_block=v4,
        ipv6_prefix=v6,
        sites=sites,
        default_growth=default_growth,
        wan_prefix=wan_prefix,
        ipv6_site_prefix=site_prefix6,
        reserved=reserved,
    )
