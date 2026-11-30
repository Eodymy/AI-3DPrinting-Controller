"""Shared helpers for the AI print controller: paths, printer access, IDs and checksums.

Every tool imports this, so the repo can live anywhere: paths are taken relative to the repo root.
The printer's address comes from PRINTER_IP, or ~/k2plus/printer_ip (written by the Pi's link service).
"""
import datetime, hashlib, json, os, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS = os.path.join(ROOT, "print-tests")
BASELINE = os.path.join(TESTS, "00_baseline")
CONFIGS = os.path.join(TESTS, "01_configs")
MODELS = os.path.join(TESTS, "02_models")
RUNS = os.path.join(TESTS, "03_runs")
MASTER = os.path.join(TESTS, "04_master")
ANALYSIS = os.path.join(TESTS, "05_analysis")


def printer_ip():
    ip = os.environ.get("PRINTER_IP")
    if not ip:
        with open(os.path.expanduser("~/k2plus/printer_ip")) as f:
            ip = f.read().strip()
    return ip


H = f"http://{printer_ip()}:7125"


def get(path, timeout=10):
    with urllib.request.urlopen(f"{H}{path}", timeout=timeout) as r:
        return json.load(r)["result"]


def query(*names):
    return get("/printer/objects/query?" + "&".join(urllib.parse.quote(n) for n in names))["status"]


def send(script, timeout=900):
    """Sends G-code and waits for the printer to accept it. Use guard.send for anything the AI decides."""
    req = urllib.request.Request(f"{H}/printer/gcode/script", json.dumps({"script": script}).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def replies(since, count=50):
    """The printer's console lines since a Unix time."""
    store = get(f"/server/gcode_store?count={count}")["gcode_store"]
    return [g for g in store if g["time"] >= since - 1]


def download(root, path, dest):
    url = f"{H}/server/files/{root}/{urllib.parse.quote(path)}"
    with urllib.request.urlopen(url, timeout=120) as r, open(dest, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def now_ms():
    return int(time.time() * 1000)


def today():
    return datetime.date.today().isoformat()


def stamp():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def pi_health():
    """Pi CPU temperature (C) and 1-minute load."""
    try:
        with open("/sys/class/thermal/thermal_zone0/temp") as f:
            temp = int(f.read()) / 1000
    except OSError:
        temp = None
    return temp, os.getloadavg()[0]


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=1, sort_keys=False)
        f.write("\n")


def read_json(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default
