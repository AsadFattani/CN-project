"""
Validation / overlap detection.

`find_overlaps` works on ANY list of (label, network) pairs, so it can check
our own output AND audit a plan somebody typed by hand (see `plan.py audit`).
"""
from __future__ import annotations

import csv
import ipaddress
from typing import List, Sequence, Tuple

from .models import Organization


def find_overlaps(items: Sequence[Tuple[str, object]]) -> List[str]:
    """
    Returns a message for every pair of networks that overlap.
    Sort by start address, then each network only has to be compared with
    the following networks that start before it ends.
    """
    problems = []
    ordered = sorted(items, key=lambda x: (x[1].version, int(x[1].network_address), x[1].prefixlen))
    for i, (la, na) in enumerate(ordered):
        for lb, nb in ordered[i + 1:]:
            if nb.version != na.version or int(nb.network_address) > int(na.broadcast_address):
                break
            if na.overlaps(nb):
                kind = "duplicate" if na == nb else "overlap"
                problems.append(f"{kind}: {la} {na}  <->  {lb} {nb}")
    return problems


def validate_plan(org: Organization) -> List[str]:
    errors: List[str] = []
    v4: List[Tuple[str, object]] = []
    v6: List[Tuple[str, object]] = []

    for s in org.all_subnets:
        if s.network is None or s.network6 is None:
            errors.append(f"{s.label}: not allocated")
            continue
        v4.append((s.label, s.network))
        v6.append((s.label, s.network6))
        usable = s.network.num_addresses - 2
        if usable < s.usable_needed:
            errors.append(f"{s.label}: {s.network} has {usable} usable, needs {s.usable_needed}")
        if not s.network.subnet_of(org.ipv4_block):
            errors.append(f"{s.label}: {s.network} outside block {org.ipv4_block}")
        if s.network6.prefixlen != 64:
            errors.append(f"{s.label}: {s.network6} is not a /64")
        if not s.network6.subnet_of(org.ipv6_prefix):
            errors.append(f"{s.label}: {s.network6} outside {org.ipv6_prefix}")
        site = org.sites[s.site_index - 1]
        if site.block is not None and not s.network.subnet_of(site.block):
            errors.append(f"{s.label}: {s.network} outside its site block {site.block}")
        if site.block6 is not None and not s.network6.subnet_of(site.block6):
            errors.append(f"{s.label}: {s.network6} outside its site block {site.block6}")
        if int(s.network.network_address) % s.network.num_addresses:
            errors.append(f"{s.label}: {s.network} not aligned")   # ipaddress forbids this anyway

    for l in org.links:
        if l.network is None:
            errors.append(f"{l.label}: not allocated")
            continue
        v4.append((l.label, l.network))
        v6.append((l.label, l.network6))
        if not l.network.subnet_of(org.ipv4_block):
            errors.append(f"{l.label}: {l.network} outside block")

    for r in org.reserved:
        v4.append((f"RESERVED", r))

    errors += find_overlaps(v4)
    errors += find_overlaps(v6)
    return errors


def audit_csv(path: str) -> List[str]:
    """Audit a hand-made plan. CSV columns: label,network"""
    items = []
    errors = []
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            try:
                items.append((row["label"], ipaddress.ip_network(row["network"].strip(), strict=True)))
            except ValueError as exc:
                errors.append(f"invalid: {row['label']} {row['network']} ({exc})")
    return errors + find_overlaps(items)
