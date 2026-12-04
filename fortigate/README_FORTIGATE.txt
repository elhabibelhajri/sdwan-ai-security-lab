FORTIGATE VERSION (FortiOS 7.0.9) - NOT TESTED ON YOUR IMAGE. Run the "?" checks below.

DEVICES : FGT-HQ, FGT-BR1, FGT-BR2 (FortiGate 7.0.9 template, >=4 adapters)
          R-ISP1, R-ISP2 (c7200 NPE-G2, Gi0/0-0/2 built in) | SW-HQ, SW-BR1, SW-BR2 (IOU L2, Ethernet ports) | SW-MGMT (Ethernet switch)
          9 VPCS | Ubuntu-AI | Ubuntu-MGMT | NAT cloud

CABLING (GNS3 label PortN = FortiOS portN)
 FGT-HQ  Port1 - SW-HQ Ethernet0/0 (trunk) | Port2 - R-ISP1 Gi0/0 | Port3 - R-ISP2 Gi0/0 | Port4 - SW-MGMT e0
 FGT-BR1 Port1 - SW-BR1 Ethernet0/0        | Port2 - R-ISP1 Gi0/1 | Port3 - R-ISP2 Gi0/1
 FGT-BR2 Port1 - SW-BR2 Ethernet0/0        | Port2 - R-ISP1 Gi0/2 | Port3 - R-ISP2 Gi0/2
 SW-HQ : Eth0/1 PC-ADMIN, Eth0/2 PC-IT, Eth0/3 SERVER-HQ, Eth1/0 PC-GUEST, Eth1/1 SERVER-DMZ, Eth1/2 Ubuntu-AI(eth0)
 SW-BR1/2: Eth0/1 VPCS users, Eth0/2 VPCS IT | Ubuntu-MGMT - SW-MGMT e1

ORDER
 1 Start ISPs + switches, paste R-ISP1/2, SW-*.
 2 Start FGTs. First login: admin / (empty password) -> set a new password.
 3 Paste FGT files BLOCK by BLOCK (telnet console can drop long pastes). Stop at the "STOP HERE" line:
   execute ping 100.64.1.1 ; execute ping 100.65.1.1 ; execute ping 100.64.1.6 (from HQ) etc.
 4 Before BLOCK 4/7/8 verify syntax:  config vpn ipsec phase1-interface / edit X / set proposal ? / abort
   config system sdwan / config service / edit 10 / set mode ? / abort ;  config router static / edit 999 / set ? / abort
 5 Verify:
   get vpn ipsec tunnel summary          (4 up on HQ, 2 up on each branch)
   diagnose vpn tunnel list
   diagnose sys sdwan health-check       (alive on both members)
   diagnose sys sdwan member
   get router info routing-table all
   VPCS PC-IT> ping 192.168.110.10
 6 Failover: shut/unplug FGT-HQ Port2 link -> traffic moves to W2; restore -> back to W1 after recoverytime.
Notes: GUEST has no policy = implicit deny. BR1<->BR2 direct traffic is not configured. Change all PSKs.
