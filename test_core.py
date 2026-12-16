import os, tempfile
os.environ["VEHICLE_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
import core
from datetime import date
core.init_db()
vid = core.add_vehicle("T", "bike", odometer=1000)
core.add_fuel(vid, "2026-11-01", 1000, 5, 100)
core.add_fuel(vid, "2026-11-10", 1200, 4, 100)   # 50 km/l -> 200 km / 4 L
f = core.fuel_logs(vid)[0]
assert f["kmpl"] == 50.0 and f["cost_per_km"] == 2.0, f
core.add_service(vid, "2026-06-01", 500, "Engine oil change", 400)
r = {x["task"]: x for x in core.reminders(vid, date(2026, 12, 8))}
assert r["Engine oil change"]["status"] == "OVERDUE"     # 700 km used of 3000, but 190 days > 180
assert r["Brake inspection"]["status"] == "NEVER LOGGED"
assert core.due_status(50, 1000) == "DUE SOON" and core.due_status(-1, 1000) == "OVERDUE"
assert core.summary(vid)["avg_kmpl"] == 50.0
print("core OK")
