# Lab setup guide (for people who have only used Packet Tracer)

You only need this for **Experiments 2–4** (ping matrix under loss, real routing tables, packet captures).
Generating the plan, Packet Tracer configs and Experiment 1 need nothing but Python.

## 0. What are all these things? (Packet Tracer translation)

| New thing | What it really is | Packet Tracer equivalent |
|---|---|---|
| **WSL2** | A real Ubuntu Linux running inside Windows | — (the "lab PC") |
| **Docker** | Runs *containers*: very small, fast virtual machines that share the Linux kernel | — |
| **containerlab** | Reads `lab.clab.yml`, starts one container per device and plugs in virtual cables | Dragging devices + cables onto the canvas |
| **FRRouting (FRR)** | Open-source router software. Its shell `vtysh` looks almost exactly like Cisco IOS | The 2911 router |
| **network-multitool** | A tiny Linux "PC" with ping, traceroute, tcpdump | PC-PT |
| **tc netem** | Linux command that adds delay / packet loss on an interface | — (Packet Tracer can't do this) |
| **tcpdump → Wireshark** | Capture real packets to a `.pcapng` file, open them in Wireshark | Simulation mode (but no file export) |

Why we can't do everything in Packet Tracer: the handout requires saved **`.pcapng` traces** and
experiments under **3 network conditions** (loss/delay with `tc netem`). Packet Tracer can't export
pcapng or add loss. So: **Packet Tracer = visual build + live demo; containerlab = measurements.**
Both run the *same* generated addressing plan.

Command cheat-sheet — FRR vs Cisco:

| Cisco IOS (Packet Tracer) | FRR (`vtysh`) |
|---|---|
| `show ip route` | `show ip route` (same) |
| `show ipv6 route` | `show ipv6 route` (same) |
| `show ip ospf neighbor` | `show ip ospf neighbor` (same) |
| `show ipv6 ospf neighbor` | `show ipv6 ospf6 neighbor` |
| `show ip ospf database` | `show ip ospf database` (same) |
| `show running-config` | `show running-config` (same) |
| `configure terminal` | `configure terminal` (same) |
| PC → Command Prompt → `ping` | `docker exec -it clab-…-h1-v10 ping 10.10.8.2` |

## 1. Install WSL2 + Ubuntu (Windows, once)

Open **PowerShell as Administrator**:

```powershell
wsl --install -d Ubuntu-24.04
```

Restart when asked, then open **Ubuntu** from the Start menu and create a username/password.
Check you are on WSL **2**: `wsl -l -v` in PowerShell should show `VERSION 2`.

Give WSL enough memory (optional, recommended): create `C:\Users\<you>\.wslconfig` containing

```ini
[wsl2]
memory=4GB
```

and run `wsl --shutdown` in PowerShell, then reopen Ubuntu.

## 2. Install Docker, containerlab and tools (inside Ubuntu)

```bash
sudo apt update
sudo apt install -y python3-venv python3-pip tcpdump traceroute iproute2 wireshark-common git

# Docker Engine (official convenience script)
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER          # then CLOSE and REOPEN the Ubuntu window

# containerlab (official installer)
bash -c "$(curl -sL https://get.containerlab.dev)"

# check
docker run --rm hello-world
containerlab version
```

If `docker` says it can't connect to the daemon: check systemd is on — `cat /etc/wsl.conf` should
contain `[boot]` / `systemd=true` (add it, then `wsl --shutdown` from PowerShell). Docker Desktop with
"WSL integration" enabled also works instead of Docker Engine.

## 3. Get the project into Linux

Work **inside the Linux home folder**, not on `C:` / OneDrive (faster, and our folder name has a space):

```bash
cp -r "/mnt/c/Users/<you>/OneDrive/Documents/CN project" ~/cn-project
cd ~/cn-project
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests          # should say OK
```

(Better for a team: put the folder in a private GitHub repo and `git clone` it here.)

## 4. Deploy the small university

```bash
python plan.py generate examples/university_small.yaml -o output/small
cd output/small/containerlab
sudo containerlab deploy -t lab.clab.yml       # first time downloads images (~5 min)
sudo containerlab inspect -t lab.clab.yml      # list of the 19 containers
```

You now have 4 FRR routers (`r1`–`r4`) and 15 hosts (`h1-v10` = site 1, VLAN 10, …).
Container names are `clab-sample-university-small-<node>`.

Open a router CLI (like clicking a router → CLI in Packet Tracer):

```bash
sudo docker exec -it clab-sample-university-small-r1 vtysh
r1# show ip ospf neighbor          # expect 2 neighbours (2.2.2.2 and 4.4.4.4), state Full
r1# show ip route                  # expect O IA 10.10.4.0/22, 10.10.8.0/23, 10.10.10.0/23
r1# show ipv6 route
r1# exit
```

Give it about **2 minutes** after deploy: FRR's watchdog usually restarts the routing daemons once during startup (you'll see "startup did not complete within timeout" in `docker logs` — that is normal), then OSPF converges within seconds.

Ping from a host:

```bash
sudo docker exec -it clab-sample-university-small-h1-v10 ping -c 3 10.10.10.2
sudo docker exec -it clab-sample-university-small-h1-v10 ping -c 3 2001:db8:acad:310::2
```

## 5. Run the experiments

Go back to the project folder (`cd ~/cn-project`) and follow **[EXPERIMENTS.md](EXPERIMENTS.md)**.

## 6. Shut it down

```bash
cd ~/cn-project/output/small/containerlab
sudo containerlab destroy -t lab.clab.yml --cleanup
```

## 7. Opening captures in Wireshark on Windows

Files inside WSL are visible in Windows Explorer at `\\wsl$\Ubuntu-24.04\home\<you>\cn-project\captures\`.
Double-click a `.pcapng` there (install Wireshark for Windows from wireshark.org if you don't have it).

## Troubleshooting

| Symptom | Fix |
|---|---|
| `permission denied … docker.sock` | you skipped `usermod -aG docker` or didn't reopen the window; or just use `sudo` |
| Image download fails / very slow | retry; university Wi-Fi sometimes blocks registries — try a phone hotspot |
| `ip -6 addr add` fails on hosts | IPv6 disabled in Docker: run `sudo sysctl -w net.ipv6.conf.all.disable_ipv6=0` and redeploy |
| OSPF neighbours stuck in `Init`/`ExStart` | check both ends are in the same subnet: `show interface brief` in `vtysh` |
| Pings fail / no OSPF neighbours right after deploy | wait 2 min (FRR startup + OSPF), then run again |
| `vtysh` says daemon not running | `docker logs clab-…-r1`; usually a typo in `frr.conf` if you edited it |
| Laptop very slow | `.wslconfig` memory, close Chrome; 19 containers need roughly 1–2 GB |
| containerlab won't run in your WSL at all | plan B: Ubuntu 24.04 in VirtualBox, same steps from section 2 |
