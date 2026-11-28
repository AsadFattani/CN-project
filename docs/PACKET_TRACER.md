# Building the generated network in Packet Tracer

This is the part you already know — the tool just does the addressing and typing for you.

## 1. Generate

```bash
python plan.py generate examples/university_small.yaml -o output/small --target pt
```

Open `output/small/packet-tracer/BUILD_SHEET.md` (VS Code shows it nicely: right-click → *Open Preview*).
It lists every device, every cable and the address each PC should receive.

## 2. Build (about 30–40 minutes for the small university)

1. **Devices**: 4 × router **2911** (R1–R4), 4 × switch **2960** (S1–S4), 15 × **PC** (one per VLAN).
   Rename each device (click → *Config* → *Display Name*) exactly as in the build sheet.
2. **Cables** exactly as in the cable table:
   - R*n* Gi0/0 → S*n* Gi0/1 (router-on-a-stick trunk)
   - PCs → switch Fa0/1, Fa0/2, … in VLAN order
   - the ring: R1 Gi0/1 ↔ R2 Gi0/2, R2 Gi0/1 ↔ R3 Gi0/2, R3 Gi0/1 ↔ R4 Gi0/2, R4 Gi0/1 ↔ R1 Gi0/2
3. **Configure**: open each device's **CLI** tab, press Enter, type `no` to the setup dialog, then paste the
   whole matching file (`R1.txt` into R1, `S1.txt` into S1, …). Paste switches first, then routers.
4. **PCs**: *Desktop → IP Configuration* → IPv4 **DHCP**, IPv6 **Automatic**.
5. Wait ~40 s (or press *Fast Forward Time* a few times) for OSPF and spanning tree to converge.

## 3. Verify and screenshot

On R1:

```
show ip interface brief
show ip ospf neighbor            ! 2 neighbours: 2.2.2.2 and 4.4.4.4, FULL
show ip route                    ! O IA 10.10.4.0/22, 10.10.8.0/23, 10.10.10.0/23 (one per site)
show ipv6 route                  ! OI 2001:db8:acad:200::/56 ... (one per site)
show ip ospf database            ! Summary Net Link States = the area ranges
```

On a PC: `ipconfig /all`, `ping <PC in another site>`, `tracert <PC in another site>`,
`ping 2001:db8:acad:310::1`.

Reachability matrix in Packet Tracer: use the *Add Complex PDU*/*Simple PDU* tool between pairs of PCs
in Simulation or Realtime mode and screenshot the PDU list (Successful / Failed). The measured
pass-rate experiment itself is done in containerlab (see EXPERIMENTS.md).

## 4. Common Packet Tracer problems

| Problem | Cause / fix |
|---|---|
| PC gets `169.254.x.x` | VLAN of the switch port wrong, or trunk not up — `show interfaces trunk` on the switch |
| `% Invalid input` on `area 1 range 2001:…` | old Packet Tracer version without OSPFv3 summarisation — leave that line out, IPv4 summary still works; mention it in the report as a simulator limitation |
| Router port red | you forgot `no shutdown` — the config already has it, check you pasted the full file |
| OSPF neighbour missing | cable on the wrong port (check against the build sheet) |
| IPv6 PC has no global address | `ipv6 unicast-routing` missing on router (it is in the file — re-paste) |

Save the `.pkt` file in the project folder (`packet-tracer/sample_university_small.pkt`) so it is part of
the submission.
