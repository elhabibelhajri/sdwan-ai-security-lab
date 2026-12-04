# Multi-site SD-WAN lab with security hardening and AI-based supervision

An emulated multi-site network (headquarters + 2 branches, two ISPs) built in **GNS3** with **FortiGate-VM 7.0.9**: four IPsec IKEv2 tunnels, SD-WAN failover, VLAN segmentation, central logging (Syslog), supervision with **Prometheus + Grafana**, and anomaly detection with an **Isolation Forest**. Security measures were added and tested (guest isolation, deny logging, port scan, admin hardening, host firewall, switch port security).

> Lab project, built for learning and an academic defense. Not a production design (see [Limitations](#limitations)).

![Topology](docs/img/topology.png)

## Architecture

![Supervision architecture](docs/img/architecture.png)

- **WAN:** two independent providers (R-ISP1, R-ISP2); each FortiGate has one interface per provider.
- **Overlay:** 4 route-based IKEv2 tunnels (HQ-BR1-W1/W2, HQ-BR2-W1/W2), SD-WAN zones, ICMP health checks, WAN1 preferred, WAN2 as backup.
- **LANs:** VLANs 10/20/30/40/70/80 at HQ, 110/120 at BR1, 210/220 at BR2; Cisco IOU L2 switches; VPCS hosts.
- **Supervision (Ubuntu-AI, VLAN 80):** `ai-engine` (FastAPI) collects Syslog on UDP 5514, probes BR1, BR2 and the HQ server every 30 s, exposes Prometheus metrics and applies an Isolation Forest. Prometheus scrapes every 15 s; Grafana shows the dashboards and evaluates an alert rule. The model only reports; it never changes a firewall.

## Results

| Test | Result |
|---|---|
| Single WAN cut (HQ port2) | W1 members dead, traffic on W2, **3 pings lost**, 4 tunnels back after resume |
| Both WANs cut | Network reported unreachable, loss 100 %, AI flag = 1, Grafana alert fires |
| Syslog | 3 sources received (HQ, BR1, BR2) |
| Isolation Forest | Trained on 162 real baseline samples; flagged the double outage |
| Guest isolation | Ping to servers times out; every drop logged (implicit deny) |
| Port scan from the AI VLAN | 8/8 ports filtered, 16 deny logs |
| Switch port security | A foreign MAC on a protected port was dropped and counted (6 violations) |
| DoS policy (ICMP flood from Kali) | Flood **detected and logged** (attack icmp_flood, action clear_session); packet drops not counted |
| Admin hardening, ufw | Configured and checked; lockout **not triggered** |

**Full list of tests with the exact commands, expected and measured results and screenshots:** [docs/TESTS.md](docs/TESTS.md) ([PDF version](docs/SDWAN_Tests_and_Commands.pdf)).

<p>
<img src="docs/img/failover-during.png" width="48%"> <img src="docs/img/grafana-double-wan-cut.png" width="48%">
<img src="docs/img/alert-firing.png" width="48%"> <img src="docs/img/nmap-filtered.png" width="48%">
</p>

## Repository layout

| Path | Content |
|---|---|
| `fortigate/` | Reference configs of FGT-HQ, FGT-BR1, FGT-BR2 (interfaces, IPsec, SD-WAN, policies) |
| `switches/`, `isp-routers/` | Switch, VPCS and provider-router configs |
| `security/` | Syslog, deny logging, admin hardening, DoS policy, switch port security |
| `ubuntu_ai/` | Docker Compose stack (ai-engine, Prometheus, Grafana), Netplan file, training script |
| `docs/TESTS.md`, `docs/SDWAN_Tests_and_Commands.pdf` | All tests: commands, expected and measured results, evidence |
| `docs/img/` | Diagrams and screenshots (`docs/img/tests/` holds the evidence of each test) |

The configs in `fortigate/` are the starting point. The evaluation licence limits the unit to **ten firewall policies**, so the final lab merged some policies; check them against your own `show firewall policy`.

## Reproduce

You need: GNS3, a **FortiGate-VM** evaluation image and Cisco images (not included, get them from the vendors), VMware or another hypervisor for an Ubuntu VM, and optionally Kali.

1. Build the topology (see `docs/img/topology.png`) and apply the configs: ISP routers, switches, then the FortiGates, then check WAN pings **before** the tunnels.
2. On the Ubuntu VM (VLAN 80, `192.168.80.10/24`, gateway `192.168.80.1`):
   ```bash
   cd ubuntu_ai
   cp .env.example .env        # set a strong GRAFANA_ADMIN_PASSWORD
   sudo docker compose up -d --build
   curl http://192.168.80.10:8000/health
   ```
3. Add the Syslog block from `security/fortigate-additions.txt` on each FortiGate (type `end` by hand and answer `y` at the port prompt).
4. Let it run about 15 to 30 minutes with no fault, then train:
   ```bash
   sudo docker compose exec ai-engine python /app/train_model.py
   sudo docker compose restart ai-engine
   ```
5. Test: suspend the HQ port2 link in GNS3 while `ping 192.168.110.10 -t` runs on a host; then suspend both WAN links and watch Grafana. Retrain if the normal latency changes.

## Security notes

- Pre-shared keys and passwords in this repo are **placeholders** (`LAB_CHANGE_ME...`). Use long random values.
- The FortiGate evaluation image offered **DES-only** IPsec proposals. This is acceptable only in an isolated lab. In production use AES-256, SHA-256 and DH 14 or higher.
- `.env`, trained models and logs are excluded by `.gitignore`. Do not publish licence files or device serial numbers.
- Run the attack tests (nmap, hping3) only against your own lab.

## Limitations

- The probes measure the path actually used, not each WAN separately; the active path after recovery was not measured.
- Isolation Forest flags about 5 % of normal samples by design, gives the same score for any total outage, and must be retrained when the baseline changes.
- The evaluation licence of this lab expires on 6 December 2026, and the security databases are outdated, so IPS, antivirus and other UTM functions were not used.
- Not yet established: administration lockout, reachability of Grafana from another VLAN with `ufw` enabled, packet-level drops of the DoS policy (the log proves detection and the action, not the dropped packets).
- The collector classes the DoS anomaly events as `error`, not `deny`, so the Grafana deny counter does not show them; search the log for `icmp_flood`.

## License

MIT, see [LICENSE](LICENSE). Vendor images and licences are not part of this repository.

Author: El Habib El Hajri, ISI Mahdia (Institut Supérieur d'Informatique de Mahdia), 2026.
