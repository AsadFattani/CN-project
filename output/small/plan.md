# Addressing plan — Sample University (small)

| Item | Value |
|---|---|
| IPv4 block | 10.10.0.0/16 |
| IPv6 prefix | 2001:db8:acad::/48 (site blocks /56, LANs /64) |
| Allocation strategy | hierarchical |
| Routing | OSPF — site LANs in area = site number, WAN links in area 0 |
| Summarisation | on |
| Sites / subnets / WAN links | 4 / 15 / 4 |
| Reserved (not touched) | 10.10.255.0/24 |
| Validation | PASSED — no overlaps, every subnet big enough |
| Allocation time | 4.51 ms |


## Site blocks

| Site | Router | IPv4 site block | IPv6 site block | Advertised IPv4 summary | Advertised IPv6 summary |
|---|---|---|---|---|---|
| Main Campus | R1 | 10.10.0.0/22 | 2001:db8:acad:100::/56 | 10.10.0.0/22 | 2001:db8:acad:100::/56 |
| Engineering Block | R2 | 10.10.8.0/23 | 2001:db8:acad:200::/56 | 10.10.8.0/23 | 2001:db8:acad:200::/56 |
| Business School | R3 | 10.10.10.0/23 | 2001:db8:acad:300::/56 | 10.10.10.0/23 | 2001:db8:acad:300::/56 |
| Hostels | R4 | 10.10.4.0/22 | 2001:db8:acad:400::/56 | 10.10.4.0/22 | 2001:db8:acad:400::/56 |
| WAN / infrastructure | — | 10.10.12.0/28 | 2001:db8:acad::/56 | not summarised (area 0) | |

## Subnets

| Site | Subnet | VLAN | Hosts (today → with growth) | Network | Mask | Gateway | Usable range | Broadcast | IPv6 /64 | IPv6 gateway |
|---|---|---|---|---|---|---|---|---|---|---|
| Main Campus | Student-WiFi | 10 | 250 → 300 | 10.10.0.0/23 | 255.255.254.0 | 10.10.0.1 | 10.10.0.1 - 10.10.1.254 | 10.10.1.255 | 2001:db8:acad:110::/64 | 2001:db8:acad:110::1 |
| Main Campus | CS-Labs | 20 | 120 → 156 | 10.10.2.0/24 | 255.255.255.0 | 10.10.2.1 | 10.10.2.1 - 10.10.2.254 | 10.10.2.255 | 2001:db8:acad:120::/64 | 2001:db8:acad:120::1 |
| Main Campus | Faculty | 30 | 50 → 60 | 10.10.3.0/26 | 255.255.255.192 | 10.10.3.1 | 10.10.3.1 - 10.10.3.62 | 10.10.3.63 | 2001:db8:acad:130::/64 | 2001:db8:acad:130::1 |
| Main Campus | Servers | 40 | 12 → 18 | 10.10.3.64/27 | 255.255.255.224 | 10.10.3.65 | 10.10.3.65 - 10.10.3.94 | 10.10.3.95 | 2001:db8:acad:140::/64 | 2001:db8:acad:140::1 |
| Engineering Block | EE-Labs | 10 | 90 → 108 | 10.10.8.0/25 | 255.255.255.128 | 10.10.8.1 | 10.10.8.1 - 10.10.8.126 | 10.10.8.127 | 2001:db8:acad:210::/64 | 2001:db8:acad:210::1 |
| Engineering Block | Workshop | 20 | 25 → 30 | 10.10.9.0/26 | 255.255.255.192 | 10.10.9.1 | 10.10.9.1 - 10.10.9.62 | 10.10.9.63 | 2001:db8:acad:220::/64 | 2001:db8:acad:220::1 |
| Engineering Block | Faculty | 30 | 40 → 48 | 10.10.9.64/26 | 255.255.255.192 | 10.10.9.65 | 10.10.9.65 - 10.10.9.126 | 10.10.9.127 | 2001:db8:acad:230::/64 | 2001:db8:acad:230::1 |
| Engineering Block | Student-WiFi | 40 | 100 → 120 | 10.10.8.128/25 | 255.255.255.128 | 10.10.8.129 | 10.10.8.129 - 10.10.8.254 | 10.10.8.255 | 2001:db8:acad:240::/64 | 2001:db8:acad:240::1 |
| Business School | Classrooms | 10 | 60 → 72 | 10.10.10.0/25 | 255.255.255.128 | 10.10.10.1 | 10.10.10.1 - 10.10.10.126 | 10.10.10.127 | 2001:db8:acad:310::/64 | 2001:db8:acad:310::1 |
| Business School | Faculty | 20 | 30 → 36 | 10.10.11.0/26 | 255.255.255.192 | 10.10.11.1 | 10.10.11.1 - 10.10.11.62 | 10.10.11.63 | 2001:db8:acad:320::/64 | 2001:db8:acad:320::1 |
| Business School | Admin | 30 | 20 → 24 | 10.10.11.64/27 | 255.255.255.224 | 10.10.11.65 | 10.10.11.65 - 10.10.11.94 | 10.10.11.95 | 2001:db8:acad:330::/64 | 2001:db8:acad:330::1 |
| Business School | Student-WiFi | 40 | 80 → 96 | 10.10.10.128/25 | 255.255.255.128 | 10.10.10.129 | 10.10.10.129 - 10.10.10.254 | 10.10.10.255 | 2001:db8:acad:340::/64 | 2001:db8:acad:340::1 |
| Hostels | Boys-Hostel | 10 | 180 → 198 | 10.10.4.0/24 | 255.255.255.0 | 10.10.4.1 | 10.10.4.1 - 10.10.4.254 | 10.10.4.255 | 2001:db8:acad:410::/64 | 2001:db8:acad:410::1 |
| Hostels | Girls-Hostel | 20 | 120 → 132 | 10.10.5.0/24 | 255.255.255.0 | 10.10.5.1 | 10.10.5.1 - 10.10.5.254 | 10.10.5.255 | 2001:db8:acad:420::/64 | 2001:db8:acad:420::1 |
| Hostels | Wardens | 30 | 10 → 11 | 10.10.6.0/28 | 255.255.255.240 | 10.10.6.1 | 10.10.6.1 - 10.10.6.14 | 10.10.6.15 | 2001:db8:acad:430::/64 | 2001:db8:acad:430::1 |

## WAN links

| Link | IPv4 | A side | B side | IPv6 | Packet Tracer ports | FRR ports |
|---|---|---|---|---|---|---|
| WAN-R1-R2 | 10.10.12.0/30 | R1 10.10.12.1 | R2 10.10.12.2 | 2001:db8:acad:1::/64 (::1 / ::2) | R1 Gi0/1 ↔ R2 Gi0/2 | r1:eth5 ↔ r2:eth6 |
| WAN-R2-R3 | 10.10.12.4/30 | R2 10.10.12.5 | R3 10.10.12.6 | 2001:db8:acad:2::/64 (::1 / ::2) | R2 Gi0/1 ↔ R3 Gi0/2 | r2:eth5 ↔ r3:eth6 |
| WAN-R3-R4 | 10.10.12.8/30 | R3 10.10.12.9 | R4 10.10.12.10 | 2001:db8:acad:3::/64 (::1 / ::2) | R3 Gi0/1 ↔ R4 Gi0/2 | r3:eth5 ↔ r4:eth5 |
| WAN-R4-R1 | 10.10.12.12/30 | R4 10.10.12.13 | R1 10.10.12.14 | 2001:db8:acad:4::/64 (::1 / ::2) | R4 Gi0/1 ↔ R1 Gi0/2 | r4:eth4 ↔ r1:eth6 |

## Address utilisation (IPv4)

| Metric | Value |
|---|---|
| Usable addresses needed (hosts + growth + gateway) | 1432 |
| Usable addresses allocated | 2106 |
| Wasted usable addresses | 674 |
| **Utilisation (with growth)** | **68.0 %** |
| Utilisation (today's hosts only) | 57.45 % |
| Share of the /16 block handed out | 3.27 % |
| Spare space kept inside site blocks (for future subnets) | 944 |

## Route summarisation

| | IPv4 | IPv6 |
|---|---|---|
| Inter-site LAN routes, all routers, **without** summarisation | 45 | 45 |
| Inter-site LAN routes, all routers, **with** summarisation | 12 | 12 |
| Reduction | 73.3 % | 73.3 % |

Per router (IPv4): R1 11→3; R2 11→3; R3 11→3; R4 12→3.

