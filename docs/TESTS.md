# Tests, commands and results

All tests of the lab with the commands used, the expected result, the measured result and the screenshot evidence. Status: **Pass** (verified with evidence), **Configured** (applied and checked, protective behaviour not fully triggered).

| # | Test | Status |
|---|---|---|
| 1 | Inter-VLAN and site-to-site connectivity | Pass |
| 2 | Baseline state of tunnels and SD-WAN | Pass |
| 3 | Single WAN failover | Pass |
| 4 | Both WANs cut | Pass |
| 5 | Syslog from the three FortiGates | Pass |
| 6 | AI stack: Docker, Prometheus, Grafana | Pass |
| 7 | Isolation Forest training | Pass |
| 8 | AI detection of the outage | Pass |
| 9 | False alarms and retraining | Pass (after fix) |
| 10 | Guest isolation and deny logging | Pass |
| 11 | Deny events in Grafana | Pass |
| 12 | Port scan from the Ubuntu VM | Pass |
| 13 | FortiGate admin hardening | Configured |
| 14 | Grafana alert on the AI flag | Pass |
| 15 | Ubuntu-AI host firewall (ufw) | Configured |
| 16 | Switch port security (SW-HQ) | Pass |
| 17 | DoS policy and ICMP flood from Kali | Pass |

## Test 1: Inter-VLAN and site-to-site connectivity

**Status:** Pass

**How to test**

Run on: *PC-IT (VPCS)*

```
ping 192.168.20.1
ping 192.168.30.10
ping 192.168.110.10
ping 192.168.210.10
```

Run on: *BR1-USERS*

```
ping 192.168.30.10
```

Run on: *SERVER-DMZ*

```
ping 192.168.70.1
```

Run on: *Kali (guest VLAN)*

```
ping -c 3 192.168.40.1   (must work)
ping -c 3 192.168.30.10  (must fail)
```

**Expected:** All pings work, except the guest host towards the servers. Run each ping twice: the first one often drops.

**Result:** PC-IT reaches its gateway, the HQ server and both branch hosts (TTL 62, about 32 ms through the tunnels); BR1-USERS reaches the HQ server; SERVER-DMZ reaches its gateway; the guest host cannot reach the server (test 10).

![PC-IT: gateway, HQ server, BR1 and BR2 hosts](img/tests/01-1-pc-it-gateway-hq-server-br1-and-br2-host.png)

*PC-IT: gateway, HQ server, BR1 and BR2 hosts*

![BR1-USERS to the HQ server](img/tests/01-2-br1-users-to-the-hq-server.png)

*BR1-USERS to the HQ server*

![SERVER-DMZ to its gateway](img/tests/01-3-server-dmz-to-its-gateway.png)

*SERVER-DMZ to its gateway*

## Test 2: Baseline state of tunnels and SD-WAN

**Status:** Pass

**How to test**

Run on: *FGT-HQ (console)*

```
get vpn ipsec tunnel summary
diagnose sys sdwan health-check
get router info routing-table all
```

**Expected:** 4 IPsec tunnels up, 4 SD-WAN members alive.

**Result:** All members alive, 0% loss, about 25 ms.

![Health-check and routes before any fault](img/tests/02-1-health-check-and-routes-before-any-fault.png)

*Health-check and routes before any fault*

## Test 3: Single WAN failover

**Status:** Pass

**How to test**

Run on: *PC-IT*

```
ping 192.168.110.10 -t
```

Run on: *GNS3*

```
right-click link FGT-HQ Port2 - R-ISP1 g0/0 > Suspend
```

Run on: *FGT-HQ (console)*

```
get vpn ipsec tunnel summary
diagnose sys sdwan health-check
get router info routing-table all
```

Run on: *GNS3*

```
Resume the link, wait 30 s, repeat the three commands
```

**Expected:** W1 members dead, traffic on W2 after a short interruption, W1 back after resume.

**Result:** HQ-BR1-W1 and HQ-BR2-W1 dead, routes only via port3 (W2); 3 pings lost (seq 40-42), then recovery; 4 tunnels up (1/1) after resume. The active path after recovery was not measured.

![During: W1 dead, W2 alive](img/tests/03-1-during-w1-dead-w2-alive.png)

*During: W1 dead, W2 alive*

![PC-IT ping: 3 timeouts](img/tests/03-2-pc-it-ping-3-timeouts.png)

*PC-IT ping: 3 timeouts*

![After resume: 4 tunnels up](img/tests/03-3-after-resume-4-tunnels-up.png)

*After resume: 4 tunnels up*

## Test 4: Both WANs cut

**Status:** Pass

**How to test**

Run on: *GNS3*

```
Suspend FGT-HQ Port2 and Port3 links
```

Run on: *PC-IT*

```
ping 192.168.110.10 -t
```

Run on: *Grafana*

```
dashboard SD-WAN | AI Monitoring
```

**Expected:** No false availability; packet loss 100%; AI flags the outage.

**Result:** FortiGate answers "Destination network unreachable"; BR1/BR2 loss 100% and anomaly flag = 1; HQ server probe unaffected. Recovered after resume.

![Both HQ WAN links suspended](img/tests/04-1-both-hq-wan-links-suspended.png)

*Both HQ WAN links suspended*

![PC-IT ping: network unreachable](img/tests/04-2-pc-it-ping-network-unreachable.png)

*PC-IT ping: network unreachable*

![Grafana: loss 100%, flag = 1](img/tests/04-3-grafana-loss-100-flag-1.png)

*Grafana: loss 100%, flag = 1*

## Test 5: Syslog from the three FortiGates

**Status:** Pass

**How to test**

Run on: *Each FortiGate (type end by hand; answer y to the port prompt)*

```
config log syslogd setting
 set status enable
 set server "192.168.80.10"
 set port 5514
 set source-ip <LAN IP of the unit>
end
show log syslogd setting
```

Run on: *Ubuntu-AI*

```
cd ~/L/ubuntu_ai
tail -n 3 data/syslog.jsonl
(python one-liner counting the "source" field of data/syslog.jsonl)
```

**Expected:** Three sources: HQ, BR1, BR2.

**Result:** 192.168.80.1: 1050 events; 192.168.110.1: 733; 192.168.210.1: 199.

![Events per source](img/tests/05-1-events-per-source.png)

*Events per source*

![Syslog and probe data on Ubuntu](img/tests/05-2-syslog-and-probe-data-on-ubuntu.png)

*Syslog and probe data on Ubuntu*

## Test 6: AI stack: Docker, Prometheus, Grafana

**Status:** Pass

**How to test**

Run on: *Ubuntu-AI*

```
cd ~/L/ubuntu_ai
sudo docker compose up -d --build
sudo docker compose ps
curl http://192.168.80.10:8000/health
curl http://192.168.80.10:8000/latest
```

Run on: *Browser*

```
http://192.168.80.10:3000
```

**Expected:** 3 containers up; probes return real measurements.

**Result:** ai-engine, prometheus and grafana running; BR1 about 26 ms, BR2 about 28 ms, HQ server about 3 ms, 0% loss.

![docker compose ps](img/tests/06-1-docker-compose-ps.png)

*docker compose ps*

![Grafana dashboard](img/tests/06-2-grafana-dashboard.png)

*Grafana dashboard*

## Test 7: Isolation Forest training

**Status:** Pass

**How to test**

Run on: *Ubuntu-AI*

```
sudo docker compose exec ai-engine python /app/train_model.py
sudo docker compose restart ai-engine
curl http://192.168.80.10:8000/health
```

**Expected:** Model saved; model_loaded = true.

**Result:** Trained on 162 real baseline samples (loss <= 5%, latency < 150 ms); model_loaded = true.

![Training output](img/tests/07-1-training-output.png)

*Training output*

![Model loaded](img/tests/07-2-model-loaded.png)

*Model loaded*

## Test 8: AI detection of the outage

**Status:** Pass

**How to test**

Run on: *Ubuntu-AI*

```
grep '"anomaly": 1' data/observations.jsonl | tail
```

**Expected:** Outage samples flagged by the model.

**Result:** BR1/BR2 samples with loss 100% have anomaly = 1, method = isolation_forest. All outage scores are identical, so the score does not rank severity.

![Flagged samples during the outage](img/tests/08-1-flagged-samples-during-the-outage.png)

*Flagged samples during the outage*

## Test 9: False alarms and retraining

**Status:** Pass (after fix)

**How to test**

Run on: *Ubuntu-AI*

```
grep '"anomaly": 1' data/observations.jsonl | grep '"loss_pct": 0.0' | tail -n 8
sudo docker compose exec ai-engine python /app/train_model.py
sudo docker compose restart ai-engine
```

**Expected:** Few flags on normal traffic.

**Result:** After the lab restart, latency was higher than the old baseline and normal samples were flagged. Retraining fixed it; the alert returned to Normal.

![Flagged samples with 0% loss](img/tests/09-1-flagged-samples-with-0-loss.png)

*Flagged samples with 0% loss*

![Alert back to Normal](img/tests/09-2-alert-back-to-normal.png)

*Alert back to Normal*

## Test 10: Guest isolation and deny logging

**Status:** Pass

**How to test**

Run on: *FGT-HQ (console)*

```
config log setting
 set fwpolicy-implicit-log enable
end
show log setting
```

Run on: *PC-GUEST and Kali*

```
ping 192.168.30.10   (must fail)
ping 192.168.40.1    (must work)
```

Run on: *Ubuntu-AI*

```
grep -c '"kind": "deny"' data/syslog.jsonl
grep '"kind": "deny"' data/syslog.jsonl | grep -oE 'srcip=[0-9.]+|dstip=[0-9.]+|policyid=[0-9]+'
```

**Expected:** Guest cannot reach servers; each drop is logged.

**Result:** 5/5 timeouts to the server, gateway reachable; 5 deny logs: srcip 192.168.40.10, dstip 192.168.30.10, policyid 0 (implicit deny). Kali also gets 100% loss to the server.

![PC-GUEST ping results](img/tests/10-1-pc-guest-ping-results.png)

*PC-GUEST ping results*

![Deny log fields](img/tests/10-2-deny-log-fields.png)

*Deny log fields*

![Kali ping results](img/tests/10-3-kali-ping-results.png)

*Kali ping results*

## Test 11: Deny events in Grafana

**Status:** Pass

**How to test**

Run on: *Grafana*

```
new dashboard Security, query: sum(sdwan_syslog_events_total{kind="deny"})
```

Run on: *PC-GUEST*

```
ping 192.168.30.10
```

**Expected:** Counter steps up after each blocked ping.

**Result:** Counter went from 5 to 10 after one more blocked ping run.

![Blocked traffic panel](img/tests/11-1-blocked-traffic-panel.png)

*Blocked traffic panel*

## Test 12: Port scan from the Ubuntu VM

**Status:** Pass

**How to test**

Run on: *Ubuntu-AI*

```
sudo apt install -y nmap
grep -c '"kind": "deny"' data/syslog.jsonl
sudo nmap -Pn -p 22,80,443,3389 192.168.10.10 192.168.20.10
grep -c '"kind": "deny"' data/syslog.jsonl
grep '"kind": "deny"' data/syslog.jsonl | tail -n 16 | grep -oE 'srcip=[0-9.]+|dstip=[0-9.]+|dstport=[0-9]+' | sort | uniq -c
```

**Expected:** All ports filtered; scan visible in logs.

**Result:** 8/8 ports filtered; deny count 10 to 26; 16 logs from 192.168.80.10, ports 22/80/443/3389 four times each. The Grafana counter restarts with ai-engine, so use the file count as reference.

![nmap: filtered](img/tests/12-1-nmap-filtered.png)

*nmap: filtered*

![Log summary](img/tests/12-2-log-summary.png)

*Log summary*

![Grafana panel](img/tests/12-3-grafana-panel.png)

*Grafana panel*

## Test 13: FortiGate admin hardening

**Status:** Configured

**How to test**

Run on: *Each FortiGate*

```
config system global
 set admintimeout 10
 set admin-lockout-threshold 3
 set admin-lockout-duration 60
end
get system global | grep lockout
get system global | grep admintimeout
```

**Expected:** Values active.

**Result:** Verified on FGT-HQ (lockout 3 tries, 60 s, timeout 10 min); applied on BR1/BR2. The lockout itself was not triggered.

![FGT-HQ values](img/tests/13-1-fgt-hq-values.png)

*FGT-HQ values*

## Test 14: Grafana alert on the AI flag

**Status:** Pass

**How to test**

Run on: *Grafana > Alerting > New alert rule*

```
query: max(sdwan_ai_anomaly_flag)
condition: Reduce (Last), Threshold IS ABOVE 0.5
evaluation 1m, pending 1m, folder Security Alerts, group ai
```

Run on: *GNS3*

```
Suspend both HQ WAN links, refresh Alert rules
```

**Expected:** Normal, then Pending, then Firing.

**Result:** Rule went to Firing during the outage and back to Normal later.

![Alert Firing](img/tests/14-1-alert-firing.png)

*Alert Firing*

![Alert Normal](img/tests/14-2-alert-normal.png)

*Alert Normal*

## Test 15: Ubuntu-AI host firewall (ufw)

**Status:** Configured

**How to test**

Run on: *Ubuntu-AI*

```
sudo ss -tulpn
sudo ufw status verbose
sudo ufw allow 5514/udp
sudo ufw allow 8000/tcp
sudo ufw allow 3000/tcp
sudo ufw enable
sudo ufw status numbered
```

**Expected:** ufw active; only 5514/udp, 8000/tcp, 3000/tcp allowed.

**Result:** ufw changed from inactive to active with the 3 rules. Services still answer locally; access from another VLAN was not re-tested after enabling it.

![Before: ufw inactive](img/tests/15-1-before-ufw-inactive.png)

*Before: ufw inactive*

![After: 3 rules](img/tests/15-2-after-3-rules.png)

*After: 3 rules*

## Test 16: Switch port security (SW-HQ)

**Status:** Pass

**How to test**

Run on: *SW-HQ (access ports only, never the trunk e0/0)*

```
interface range ethernet 0/1 - 3
interface range ethernet 1/0 - 2
 switchport mode access
 switchport port-security
 switchport port-security maximum 1
 switchport port-security mac-address sticky
 switchport port-security violation restrict
show port-security
show port-security address
show port-security interface ethernet 1/0
```

Run on: *Violation test*

```
replace the machine on the guest port (e1/0) by another host and ping the gateway
```

Run on: *VPCS*

```
ip 192.168.40.10/24 192.168.40.1
show
ping 192.168.40.1
```

**Expected:** The protected MAC keeps working; a different MAC is dropped and counted.

**Result:** Et1/0 had learned Kali (000c.299c.6583). A VPCS with the MAC 0050.7966.6803 could not reach the gateway; SW-HQ showed that last source address and a Security Violation Count of 6, on Et1/0 only. Kali was reconnected and answered again.

![Intruder VPCS: gateway not reachable](img/tests/16-1-intruder-vpcs-gateway-not-reachable.png)

*Intruder VPCS: gateway not reachable*

![Et1/0: violation count 6](img/tests/16-2-et1-0-violation-count-6.png)

*Et1/0: violation count 6*

![Violations on Et1/0 only](img/tests/16-3-violations-on-et1-0-only.png)

*Violations on Et1/0 only*

## Test 17: DoS policy and ICMP flood from Kali

**Status:** Pass

**How to test**

Run on: *FGT-HQ (console)*

```
config firewall DoS-policy
 edit 1
 set interface "VLAN40_GUEST"
 (anomaly icmp_flood: enable, log, block, threshold 50)
show firewall DoS-policy
```

Run on: *Ubuntu-AI*

```
grep -ci 'icmp_flood' data/syslog.jsonl
(run the flood from Kali)
grep -ci 'icmp_flood' data/syslog.jsonl
grep -i 'icmp_flood' data/syslog.jsonl | tail -n 3
```

Run on: *Kali*

```
sudo timeout 10 hping3 --icmp --flood 192.168.40.1
```

**Expected:** The firewall detects the flood and logs an anomaly event.

**Result:** The icmp_flood event count rose from 14 to 15 after a 10 s flood (640 606 packets from Kali, 192.168.40.10). The event shows type utm, subtype anomaly, attack icmp_flood, source interface VLAN40_GUEST, DoS-policy id 1, action clear_session and the message icmp_flood, 51 > threshold 50. Detection and the action are logged; packet-by-packet drops were not counted. The collector classes these events as error, not deny, so the Grafana deny counter does not move.

![10 s flood from Kali](img/tests/17-1-10-s-flood-from-kali.png)

*10 s flood from Kali*

![New icmp_flood event: DoS-policy, clear_session](img/tests/17-2-new-icmp-flood-event-dos-policy-clear-se.png)

*New icmp_flood event: DoS-policy, clear_session*

![DoS policy configuration](img/tests/17-3-dos-policy-configuration.png)

*DoS policy configuration*
