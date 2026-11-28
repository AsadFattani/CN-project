"""
IPv4/IPv6 Address Planner (CS3001 Project 16).

Typical use:
    from planner import load_org, build_plan
    org = load_org("examples/university_small.yaml")
    result = build_plan(org, strategy="hierarchical")
"""
from __future__ import annotations

import copy
import time

from .ipv4 import STRATEGIES, AllocationError, allocate_ipv4, utilization
from .ipv6 import allocate_ipv6
from .loader import InputError, load_org, org_from_dict
from .models import Organization
from .summarize import all_summaries, route_counts
from .topology import build_links
from .validate import validate_plan

__all__ = ["load_org", "org_from_dict", "build_plan", "STRATEGIES",
           "AllocationError", "InputError"]


def build_plan(org: Organization, strategy: str = "hierarchical", copy_org: bool = True) -> dict:
    """Run every step and return the filled-in org plus metrics."""
    if copy_org:
        org = copy.deepcopy(org)
    t0 = time.perf_counter()
    build_links(org)
    allocate_ipv4(org, strategy)
    allocate_ipv6(org)
    alloc_ms = (time.perf_counter() - t0) * 1000.0
    errors = validate_plan(org)
    return {
        "org": org,
        "strategy": strategy,
        "allocation_ms": alloc_ms,
        "errors": errors,
        "utilization": utilization(org),
        "summaries": all_summaries(org),
        "routes_v4": route_counts(org, 4),
        "routes_v6": route_counts(org, 6),
    }
