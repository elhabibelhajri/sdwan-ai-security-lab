"""SD-WAN teaching lab: UDP syslog + ICMP metrics + optional Isolation Forest.
Observation only: it never changes router configuration."""
import json, os, re, socket, subprocess, threading, time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
from fastapi import FastAPI
from prometheus_client import Counter, Gauge, make_asgi_app

DATA = Path('/app/data')
DATA.mkdir(parents=True, exist_ok=True)
OBSERVATIONS = DATA / 'observations.jsonl'
EVENTS = DATA / 'syslog.jsonl'
MODEL = DATA / 'isolation_forest.joblib'
PROBE_SECONDS = max(10, int(os.getenv('PROBE_SECONDS', '30')))

TARGETS = {}
for spec in os.getenv('PROBE_TARGETS', 'BR1:192.168.110.10,BR2:192.168.210.10').split(','):
    if ':' in spec:
        label, ip = spec.split(':', 1)
        TARGETS[label.strip()] = ip.strip()

latency = Gauge('sdwan_probe_latency_ms', 'Average RTT in ms', ['site'])
variation = Gauge('sdwan_probe_rtt_mdev_ms', 'Ping RTT mdev (not full jitter)', ['site'])
loss = Gauge('sdwan_probe_packet_loss_pct', 'ICMP packet loss %', ['site'])
reachable = Gauge('sdwan_probe_reachable', '1 if at least one ping returned', ['site'])
anomaly = Gauge('sdwan_ai_anomaly_flag', '1 = anomaly, 0 = normal', ['site'])
score = Gauge('sdwan_ai_anomaly_score', 'Negated IsolationForest decision function; higher = more unusual', ['site'])
syslog_events = Counter('sdwan_syslog_events_total', 'Syslog messages received', ['source', 'kind'])

models_lock = threading.Lock()
current_model = None
model_mtime = None
last_probe = {}
recent_events = []


def utcnow():
    return datetime.now(timezone.utc).isoformat()


def kind_of_message(message):
    m = message.lower()
    if any(s in m for s in ('error', 'fail', 'down', 'crit')):
        return 'error'
    if any(s in m for s in ('deny', 'blocked', 'reject', 'denied')):
        return 'deny'
    if any(s in m for s in ('vpn', 'ipsec', 'ike', 'isakmp', 'tunnel', 'ospf', 'track')):
        return 'vpn'
    return 'other'


def syslog_collector():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(('0.0.0.0', 5514))
    while True:
        payload, source = sock.recvfrom(65535)
        msg = payload.decode('utf-8', errors='replace')
        kind = kind_of_message(msg)
        src = source[0]
        syslog_events.labels(src, kind).inc()
        event = {'time': utcnow(), 'source': src, 'kind': kind, 'message': msg[:8000]}
        with EVENTS.open('a', encoding='utf8') as f:
            f.write(json.dumps(event, ensure_ascii=False) + '\n')
        recent_events.append(event)
        del recent_events[:-50]


def load_model():
    global current_model, model_mtime
    if not MODEL.exists():
        return None
    modified = MODEL.stat().st_mtime
    with models_lock:
        if modified != model_mtime:
            current_model = joblib.load(MODEL)
            model_mtime = modified
        return current_model


def ping_metrics(ip):
    p = subprocess.run(['ping', '-n', '-c', '4', '-W', '1', ip],
                       capture_output=True, text=True, timeout=12, check=False)
    out = p.stdout + '\n' + p.stderr
    l = re.search(r'(\d+(?:\.\d+)?)% packet loss', out)
    r = re.search(r'(?:rtt|round-trip) min/avg/max/(?:mdev|stddev) = [\d.]+/([\d.]+)/[\d.]+/([\d.]+)', out)
    pct = float(l.group(1)) if l else 100.0
    avg = float(r.group(1)) if r else 0.0
    mdev = float(r.group(2)) if r else 0.0
    return avg, mdev, pct


def monitor():
    while True:
        for site, ip in TARGETS.items():
            try:
                avg, mdev, pct = ping_metrics(ip)
                obs = {'time': utcnow(), 'site': site, 'ip': ip,
                       'latency_ms': avg, 'rtt_mdev_ms': mdev, 'loss_pct': pct}
                x = np.array([[avg, mdev, pct]], dtype=float)
                model = load_model()
                if model is not None:
                    confidence = -float(model.decision_function(x)[0])
                    abnormal = int(model.predict(x)[0] == -1)
                    method = 'isolation_forest'
                else:
                    abnormal = int(pct >= 20 or (pct < 100 and avg >= 150))
                    confidence = pct / 100.0 + avg / 1000.0
                    method = 'rules_only'
                obs.update(anomaly=abnormal, method=method, score=confidence)
                with OBSERVATIONS.open('a', encoding='utf8') as f:
                    f.write(json.dumps(obs) + '\n')
                last_probe[site] = obs
                latency.labels(site).set(avg)
                variation.labels(site).set(mdev)
                loss.labels(site).set(pct)
                reachable.labels(site).set(int(pct < 100))
                anomaly.labels(site).set(abnormal)
                score.labels(site).set(confidence)
            except Exception as exc:
                print(f'probe error for {site}: {exc}', flush=True)
        time.sleep(PROBE_SECONDS)


@asynccontextmanager
async def lifespan(app):
    threading.Thread(target=syslog_collector, daemon=True).start()
    threading.Thread(target=monitor, daemon=True).start()
    yield


app = FastAPI(title='SD-WAN observability + AI (lab)', lifespan=lifespan)
app.mount('/metrics', make_asgi_app())


@app.get('/health')
def health():
    return {'status': 'ok', 'model_loaded': MODEL.exists(), 'targets': TARGETS}


@app.get('/latest')
def latest():
    return {'measurements': list(last_probe.values()), 'recent_events': recent_events[-15:]}
