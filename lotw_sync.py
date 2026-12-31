#!/usr/bin/env python3
"""Ambil log LoTW lalu tulis data.json untuk dashboard.
Butuh env LOTW_USER dan LOTW_PASS."""
import datetime, json, os, re, sys, urllib.parse, urllib.request

URL = "https://lotw.arrl.org/lotwuser/lotwreport.adi"
TAG = re.compile(r"<(\w+)(?::(\d+)(?::\w)?)?>", re.I)
KEEP = ("call qso_date time_on band freq mode submode vucc_grids prop_mode sat_name station_callsign "
        "country dxcc gridsquare my_gridsquare cqz qsl_rcvd").split()

def fetch(**extra):
    q = {"login": os.environ["LOTW_USER"], "password": os.environ["LOTW_PASS"],
         "qso_query": 1, "qso_withown": "yes", "qso_mydetail": "yes", **extra}
    print("Meminta LoTW:", extra, flush=True)
    with urllib.request.urlopen(URL + "?" + urllib.parse.urlencode(q), timeout=280) as r:
        text = r.read().decode("utf-8", "replace")
    # jangan cetak URL: berisi password
    if not re.search("<eoh>", text, re.I) or "<APP_LoTW_EOF>" not in text.upper().replace("LOTW", "LoTW"):
        sys.exit(f"LoTW gagal. Panjang balasan {len(text)}. Awal balasan:\n{text[:400]}")
    head = re.split("<eoh>", text, flags=re.I)[0]
    for name in ("LASTQSORX", "LASTQSL"):
        m = re.search(rf"<APP_LoTW_{name}:\d+>([\d\- :]+)", head, re.I)
        if m:
            state[name] = m[1].strip()
    return list(parse(text))

def parse(text):
    body = re.split("<eoh>", text, flags=re.I)[-1]
    rec, pos = {}, 0
    while m := TAG.search(body, pos):
        name, n = m[1].lower(), int(m[2] or 0)
        pos = m.end() + n
        if name == "eor":
            yield rec
            rec = {}
        elif name in KEEP:
            rec[name] = body[m.end():pos].strip()

def key(r):
    return (r.get("call"), r.get("qso_date"), r.get("time_on", "")[:4],
            r.get("band"), r.get("mode"))

def load(name, default):
    if not os.path.exists(name):
        return default
    with open(name) as f:
        return json.load(f)

# Tanpa data.json: unduh penuh. Tanpa state.json: mundur 30 hari.
# Untuk memaksa unduh penuh, hapus data.json dan state.json.
log = {key(r): r for r in load("data.json", [])}
state = load("state.json", {})
awal = "1900-01-01"
mundur = str(datetime.date.today() - datetime.timedelta(days=30)) if log else awal
qso_since = state.get("LASTQSORX", mundur) if log else awal
qsl_since = state.get("LASTQSL", mundur) if log else awal

for r in fetch(qso_qsl="no", qso_qsorxsince=qso_since):
    old = log.setdefault(key(r), {})
    if old.get("qsl_rcvd") == "Y":
        r.pop("qsl_rcvd", None)   # jangan turunkan status konfirmasi
    old.update(r)
for c in fetch(qso_qsl="yes", qso_qslsince=qsl_since, qso_qsldetail="yes"):
    log.setdefault(key(c), {}).update(c, qsl_rcvd="Y")

req = urllib.request.Request("https://www.country-files.com/cty/cty.dat",
                             headers={"User-Agent": "lotw-dashboard"})
with urllib.request.urlopen(req, timeout=60) as r, open("cty.dat", "wb") as f:
    f.write(r.read())

with open("data.json", "w") as f:
    json.dump(list(log.values()), f, separators=(",", ":"))
with open("state.json", "w") as f:
    json.dump(state, f)
print(len(log), "QSO ditulis ke data.json")
