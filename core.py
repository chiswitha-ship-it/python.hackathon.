"""Shared logic for the Vehicle Service & Mileage Tracker (SQLite, no UI code)."""
import os, sqlite3
from datetime import date, datetime

DB_PATH = os.environ.get("VEHICLE_DB", os.path.join(os.path.dirname(__file__), "data", "vehicle.db"))

DEFAULT_RULES = {
    "bike": [("Engine oil change", 3000, 180), ("Chain lube & tension", 500, 30),
             ("Brake inspection", 5000, 180), ("Tyre pressure check", 0, 14), ("Insurance renewal", 0, 365)],
    "car":  [("Engine oil change", 10000, 365), ("Tyre rotation", 8000, 180),
             ("Brake inspection", 10000, 365), ("Tyre pressure check", 0, 14),
             ("Insurance renewal", 0, 365), ("PUC renewal", 0, 180)],
}
SERVICE_CATEGORIES = ["Engine oil change", "Chain lube & tension", "Tyre rotation", "Brake inspection",
                      "Tyre pressure check", "Insurance renewal", "PUC renewal", "Repair", "Parking", "Toll", "Other"]

def conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c

def init_db():
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS vehicles(id INTEGER PRIMARY KEY, name TEXT, kind TEXT, make_model TEXT,
            year INTEGER, fuel TEXT, odometer REAL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS fuel_logs(id INTEGER PRIMARY KEY, vehicle_id INTEGER, date TEXT,
            odometer REAL, litres REAL, price_per_l REAL);
        CREATE TABLE IF NOT EXISTS services(id INTEGER PRIMARY KEY, vehicle_id INTEGER, date TEXT,
            odometer REAL, category TEXT, cost REAL, notes TEXT);
        CREATE TABLE IF NOT EXISTS rules(id INTEGER PRIMARY KEY, vehicle_id INTEGER, task TEXT,
            interval_km REAL, interval_days INTEGER);
        """)

def _rows(sql, args=()):
    with conn() as c:
        return [dict(r) for r in c.execute(sql, args).fetchall()]

def add_vehicle(name, kind, make_model="", year=None, fuel="Petrol", odometer=0):
    with conn() as c:
        vid = c.execute("INSERT INTO vehicles(name,kind,make_model,year,fuel,odometer) VALUES(?,?,?,?,?,?)",
                        (name, kind, make_model, year, fuel, odometer)).lastrowid
        for task, km, days in DEFAULT_RULES.get(kind, DEFAULT_RULES["car"]):
            c.execute("INSERT INTO rules(vehicle_id,task,interval_km,interval_days) VALUES(?,?,?,?)",
                      (vid, task, km, days))
    return vid

def list_vehicles():
    return _rows("SELECT * FROM vehicles ORDER BY id")

def get_vehicle(vid):
    r = _rows("SELECT * FROM vehicles WHERE id=?", (vid,))
    return r[0] if r else None

def _bump_odometer(c, vid, odo):
    c.execute("UPDATE vehicles SET odometer=MAX(odometer,?) WHERE id=?", (odo, vid))

def add_fuel(vid, d, odometer, litres, price_per_l):
    if litres <= 0 or odometer <= 0:
        raise ValueError("Litres and odometer must be positive")
    with conn() as c:
        c.execute("INSERT INTO fuel_logs(vehicle_id,date,odometer,litres,price_per_l) VALUES(?,?,?,?,?)",
                  (vid, str(d), odometer, litres, price_per_l))
        _bump_odometer(c, vid, odometer)

def add_service(vid, d, odometer, category, cost, notes=""):
    with conn() as c:
        c.execute("INSERT INTO services(vehicle_id,date,odometer,category,cost,notes) VALUES(?,?,?,?,?,?)",
                  (vid, str(d), odometer, category, cost, notes))
        _bump_odometer(c, vid, odometer)

def services(vid):
    return _rows("SELECT * FROM services WHERE vehicle_id=? ORDER BY date DESC, odometer DESC", (vid,))

def fuel_logs(vid):
    """Fuel rows (newest first) with km/l and cost/km using the full-tank method."""
    rows = _rows("SELECT * FROM fuel_logs WHERE vehicle_id=? ORDER BY odometer", (vid,))
    for i, r in enumerate(rows):
        r["cost"] = round(r["litres"] * r["price_per_l"], 2)
        if i == 0:
            r["km"] = r["kmpl"] = r["cost_per_km"] = None
        else:
            km = r["odometer"] - rows[i - 1]["odometer"]
            r["km"] = km
            r["kmpl"] = round(km / r["litres"], 2) if km > 0 else None
            r["cost_per_km"] = round(r["cost"] / km, 2) if km > 0 else None
    return list(reversed(rows))

def due_status(remaining, interval):
    if remaining < 0:
        return "OVERDUE"
    return "DUE SOON" if remaining <= 0.1 * interval else "OK"

def reminders(vid, today=None):
    today = today or date.today()
    v = get_vehicle(vid)
    out = []
    for r in _rows("SELECT * FROM rules WHERE vehicle_id=?", (vid,)):
        last = _rows("SELECT date, odometer FROM services WHERE vehicle_id=? AND category=? "
                     "ORDER BY date DESC LIMIT 1", (vid, r["task"]))
        last = last[0] if last else None
        km_left = days_left = None
        if last:
            if r["interval_km"]:
                km_left = r["interval_km"] - (v["odometer"] - last["odometer"])
            if r["interval_days"]:
                since = (today - datetime.strptime(last["date"], "%Y-%m-%d").date()).days
                days_left = r["interval_days"] - since
        statuses = []
        if km_left is not None: statuses.append(due_status(km_left, r["interval_km"]))
        if days_left is not None: statuses.append(due_status(days_left, r["interval_days"]))
        status = "NEVER LOGGED" if not last else (
            "OVERDUE" if "OVERDUE" in statuses else "DUE SOON" if "DUE SOON" in statuses else "OK")
        out.append({"task": r["task"], "last_done": last["date"] if last else "-",
                    "km_left": km_left, "days_left": days_left, "status": status})
    order = {"OVERDUE": 0, "DUE SOON": 1, "NEVER LOGGED": 2, "OK": 3}
    return sorted(out, key=lambda x: order[x["status"]])

def summary(vid):
    f = [r for r in fuel_logs(vid)]
    s = services(vid)
    km_vals = [r["km"] for r in f if r["km"]]
    lit_vals = [r["litres"] for r in f if r["km"]]
    fuel_cost = sum(r["cost"] for r in f)
    svc_cost = sum(x["cost"] or 0 for x in s)
    total_km = sum(km_vals)
    avg = round(total_km / sum(lit_vals), 2) if total_km else None
    last = next((r["kmpl"] for r in f if r["kmpl"]), None)
    alert = None
    if avg and last and last < 0.85 * avg:
        alert = f"Last mileage ({last} km/l) is >15% below your average ({avg}). Check tyre pressure, air filter, chain/brakes."
    return {"fuel_cost": round(fuel_cost, 2), "service_cost": round(svc_cost, 2),
            "total_cost": round(fuel_cost + svc_cost, 2), "avg_kmpl": avg, "last_kmpl": last,
            "cost_per_km": round((fuel_cost + svc_cost) / total_km, 2) if total_km else None,
            "tracked_km": total_km, "alert": alert}

def monthly_costs(vid):
    m = {}
    for r in fuel_logs(vid):
        m.setdefault(r["date"][:7], {"Fuel": 0, "Service": 0})["Fuel"] += r["cost"]
    for x in services(vid):
        m.setdefault(x["date"][:7], {"Fuel": 0, "Service": 0})["Service"] += x["cost"] or 0
    return [{"month": k, **{a: round(b, 2) for a, b in v.items()}} for k, v in sorted(m.items())]

def seed_demo():
    if list_vehicles():
        return
    vid = add_vehicle("My Splendor", "bike", "Hero Splendor+", 2020, "Petrol", 12400)
    for d, o, l in [("2026-09-01", 11800, 8.0), ("2026-09-20", 12050, 5.0), ("2026-10-12", 12250, 4.8), ("2026-11-15", 12400, 4.9)]:
        add_fuel(vid, d, o, l, 104.5)
    add_service(vid, "2026-06-10", 10500, "Engine oil change", 450, "Castrol 10W30")
    add_service(vid, "2026-10-20", 12300, "Chain lube & tension", 80)
