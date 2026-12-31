#!/usr/bin/env python3
"""Ambil log LoTW lalu tulis data.json untuk dashboard.
Butuh env LOTW_USER dan LOTW_PASS."""
import json, os, re, sys, urllib.parse, urllib.request

URL = "https://lotw.arrl.org/lotwuser/lotwreport.adi"
TAG = re.compile(r"<(\w+)(?::(\d+)(?::\w)?)?>", re.I)
KEEP = ("call qso_date time_on band freq mode submode vucc_grids prop_mode sat_name station_callsign "
        "country dxcc gridsquare my_gridsquare cqz qsl_rcvd").split()

def fetch(**extra):
    q = {"login": os.environ["LOTW_USER"], "password": os.environ["LOTW_PASS"],
         "qso_query": 1, "qso_withown": "yes", "qso_mydetail": "yes", **extra}
    with urllib.request.urlopen(URL + "?" + urllib.parse.urlencode(q), timeout=280) as r:
        text = r.read().decode("utf-8", "replace")
    # jangan cetak URL: berisi password
    if not re.search("<eoh>", text, re.I) or "<APP_LoTW_EOF>" not in text.upper().replace("LOTW", "LoTW"):
        sys.exit("LoTW gagal / unduhan tidak lengkap. Cek login.")
    return parse(text)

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

log = {key(r): r for r in fetch(qso_qsl="no", qso_qsorxsince="1900-01-01")}
for c in fetch(qso_qsl="yes", qso_qslsince="1900-01-01", qso_qsldetail="yes"):
    log.setdefault(key(c), {}).update(c, qsl_rcvd="Y")

req = urllib.request.Request("https://www.country-files.com/cty/cty.dat",
                             headers={"User-Agent": "lotw-dashboard"})
with urllib.request.urlopen(req, timeout=60) as r, open("cty.dat", "wb") as f:
    f.write(r.read())

with open("data.json", "w") as f:
    json.dump(list(log.values()), f, separators=(",", ":"))
print(len(log), "QSO ditulis ke data.json")
