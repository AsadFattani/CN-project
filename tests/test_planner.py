"""
Correctness tests  ->  "allocation correctness" + "overlap detection" metrics.

Run:  python -m unittest discover -s tests -v
"""
import ipaddress
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from planner import AllocationError, InputError, build_plan, load_org, org_from_dict  # noqa: E402
from planner.ipv4 import allocate                                                     # noqa: E402
from planner.validate import audit_csv, find_overlaps                                 # noqa: E402

EXAMPLES = [os.path.join(ROOT, "examples", f) for f in
            ("university_small.yaml", "university_medium.yaml", "university_large.yaml")]
N = ipaddress.ip_network


def small_org(**overrides):
    data = {
        "organization": "Test", "ipv4_block": "192.168.0.0/22", "ipv6_prefix": "2001:db8:1::/48",
        "default_growth": 0,
        "sites": [
            {"name": "A", "subnets": [{"name": "x", "hosts": 100}, {"name": "y", "hosts": 50}]},
            {"name": "B", "subnets": [{"name": "x", "hosts": 20}, {"name": "y", "hosts": 10}]},
            {"name": "C", "subnets": [{"name": "x", "hosts": 5}]},
        ],
    }
    data.update(overrides)
    return org_from_dict(data)


class TestSizing(unittest.TestCase):
    def test_textbook_sizes(self):
        org = small_org()
        a = org.sites[0].subnets
        # 100 hosts + gateway = 101 usable -> 103 total -> /25 (128)
        self.assertEqual(a[0].prefixlen_needed, 25)
        # 50 + 1 = 51 usable -> 53 -> /26 (64)
        self.assertEqual(a[1].prefixlen_needed, 26)

    def test_exact_boundary(self):
        # 61 hosts + gw = 62 usable = exactly a /26 (64 - 2)
        org = small_org(sites=[{"name": "A", "subnets": [{"name": "x", "hosts": 61}]},
                               {"name": "B", "subnets": [{"name": "x", "hosts": 62}]}])
        self.assertEqual(org.sites[0].subnets[0].prefixlen_needed, 26)
        self.assertEqual(org.sites[1].subnets[0].prefixlen_needed, 25)

    def test_growth_rounding(self):
        org = small_org(sites=[{"name": "A", "growth": 10, "subnets": [{"name": "x", "hosts": 180}]},
                               {"name": "B", "subnets": [{"name": "x", "hosts": 1}]}])
        self.assertEqual(org.sites[0].subnets[0].hosts_with_growth, 198)   # not 199


class TestAllocator(unittest.TestCase):
    def test_largest_first_packs_from_bottom(self):
        got = allocate(N("10.0.0.0/24"), [("a", 26), ("b", 25), ("c", 27)])
        self.assertEqual(got["b"], N("10.0.0.0/25"))
        self.assertEqual(got["a"], N("10.0.0.128/26"))
        self.assertEqual(got["c"], N("10.0.0.192/27"))

    def test_reserved_is_avoided(self):
        got = allocate(N("10.0.0.0/24"), [("a", 25)], reserved=[N("10.0.0.0/26")])
        self.assertEqual(got["a"], N("10.0.0.128/25"))

    def test_does_not_fit(self):
        with self.assertRaises(AllocationError):
            allocate(N("10.0.0.0/24"), [("a", 25), ("b", 25), ("c", 25)])


class TestPlans(unittest.TestCase):
    def check(self, res):
        org = res["org"]
        self.assertEqual(res["errors"], [], res["errors"])
        nets4 = [s.network for s in org.all_subnets] + [l.network for l in org.links]
        nets6 = [s.network6 for s in org.all_subnets] + [l.network6 for l in org.links]
        for a in range(len(nets4)):
            for b in range(a + 1, len(nets4)):
                self.assertFalse(nets4[a].overlaps(nets4[b]), f"{nets4[a]} vs {nets4[b]}")
                self.assertFalse(nets6[a].overlaps(nets6[b]), f"{nets6[a]} vs {nets6[b]}")
        for s in org.all_subnets:
            self.assertTrue(s.network.subnet_of(org.ipv4_block))
            self.assertGreaterEqual(s.network.num_addresses - 2, s.usable_needed)
            self.assertEqual(s.network6.prefixlen, 64)
            self.assertIn(s.gateway, s.network)
        for r in org.reserved:
            for n in nets4:
                self.assertFalse(n.overlaps(r))

    def test_examples_all_strategies(self):
        for path in EXAMPLES:
            org = load_org(path)
            for st in ("hierarchical", "flat"):
                with self.subTest(org=path, strategy=st):
                    self.check(build_plan(org, st))

    def test_fixed_small_fits_medium_does_not(self):
        self.check(build_plan(load_org(EXAMPLES[0]), "fixed"))
        with self.assertRaises(AllocationError):
            build_plan(load_org(EXAMPLES[1]), "fixed")

    def test_hierarchical_sites_summarise_to_one_route(self):
        res = build_plan(load_org(EXAMPLES[0]), "hierarchical")
        for s in res["summaries"]:
            self.assertTrue(s["supernet_safe"], s)
            self.assertEqual(s["advertised_prefixes"], 1)
        n = len(res["org"].sites)
        self.assertEqual(res["routes_v4"]["total_after"], n * (n - 1))

    def test_ipv6_nibble_readable(self):
        res = build_plan(load_org(EXAMPLES[0]))
        site1 = res["org"].sites[0]
        self.assertEqual(site1.block6, N("2001:db8:acad:100::/56"))
        self.assertEqual(site1.subnets[0].network6, N("2001:db8:acad:110::/64"))   # VLAN 10
        for site in res["org"].sites:
            self.assertEqual(site.block6.prefixlen % 4, 0)

    def test_vlsm_beats_fixed(self):
        org = load_org(EXAMPLES[0])
        v = build_plan(org, "hierarchical")["utilization"]["utilization_pct"]
        f = build_plan(org, "fixed")["utilization"]["utilization_pct"]
        self.assertGreater(v, f)


class TestValidation(unittest.TestCase):
    def test_bad_input(self):
        with self.assertRaises(InputError):
            small_org(ipv4_block="8.8.8.0/24")          # not private
        with self.assertRaises(InputError):
            small_org(ipv6_prefix="2001:db8::/56")      # not a /48
        with self.assertRaises(InputError):
            small_org(ipv4_block="10.0.0.1/24")         # host bits set

    def test_overlap_detector(self):
        items = [("A", N("10.0.0.0/24")), ("B", N("10.0.0.128/25")), ("C", N("10.0.1.0/24")),
                 ("D", N("10.0.1.0/24")), ("E", N("10.0.2.0/24"))]
        problems = find_overlaps(items)
        self.assertEqual(len(problems), 2)       # A/B overlap, C/D duplicate
        self.assertTrue(any("duplicate" in p for p in problems))

    def test_audit_example_file(self):
        problems = audit_csv(os.path.join(ROOT, "examples", "audit_bad_plan.csv"))
        # 1 invalid + Labs/Faculty + Admin duplicate + Servers inside BOTH Admin entries
        self.assertEqual(len(problems), 5)


if __name__ == "__main__":
    unittest.main()
