"""Vehicle Service & Mileage Tracker - NiceGUI interface (uses the same core.py / data/vehicle.db)."""
from datetime import date
from nicegui import ui
import core

core.init_db()
STATUS_COLOR = {"OVERDUE": "red", "DUE SOON": "orange", "NEVER LOGGED": "grey", "OK": "green"}
state = {"vid": None}


def fmt(v, prefix="", suffix="", nd=0):
    return "–" if v is None else f"{prefix}{v:,.{nd}f}{suffix}"


@ui.page("/")
def main():
    ui.colors(primary="#0f766e")
    vehicles = core.list_vehicles()
    if state["vid"] is None and vehicles:
        state["vid"] = vehicles[0]["id"]

    with ui.header().classes("items-center justify-between"):
        ui.label("🛵 Vehicle Service & Mileage Tracker").classes("text-xl font-bold")
        picker = ui.select({v["id"]: f"{v['name']} ({v['kind']})" for v in vehicles},
                           value=state["vid"], label="Vehicle",
                           on_change=lambda e: (state.update(vid=e.value), body.refresh())
                           ).props("dark dense outlined").classes("w-56")
        with ui.row():
            if not vehicles:
                ui.button("Load demo data", on_click=lambda: (core.seed_demo(), ui.navigate.reload())).props("flat")
            ui.button("Add vehicle", icon="add", on_click=lambda: add_vehicle_dialog.open()).props("flat")

    with ui.dialog() as add_vehicle_dialog, ui.card().classes("w-96"):
        ui.label("Add vehicle").classes("text-lg font-bold")
        n = ui.input("Nickname").classes("w-full")
        k = ui.select(["bike", "car"], value="bike", label="Type").classes("w-full")
        mm = ui.input("Make & model").classes("w-full")
        y = ui.number("Year", value=2020, format="%.0f").classes("w-full")
        fu = ui.select(["Petrol", "Diesel", "CNG", "Electric"], value="Petrol", label="Fuel").classes("w-full")
        o = ui.number("Odometer (km)", value=0).classes("w-full")

        def save_vehicle():
            if not (n.value or "").strip():
                ui.notify("Enter a nickname", type="warning"); return
            state["vid"] = core.add_vehicle(n.value.strip(), k.value, mm.value or "", int(y.value or 2020),
                                            fu.value, o.value or 0)
            add_vehicle_dialog.close(); ui.navigate.reload()
        ui.button("Save", on_click=save_vehicle)

    if not vehicles:
        ui.label("No vehicles yet. Add one or load demo data.").classes("text-gray-500 p-6")
        return

    @ui.refreshable
    def body():
        vid = state["vid"]
        s = core.summary(vid)
        veh = core.get_vehicle(vid)

        with ui.row().classes("w-full gap-4"):
            for title, val, icon in [
                ("Odometer", fmt(veh["odometer"], suffix=" km"), "speed"),
                ("Avg mileage", fmt(s["avg_kmpl"], suffix=" km/l", nd=2), "local_gas_station"),
                ("Cost per km", fmt(s["cost_per_km"], "₹", nd=2), "payments"),
                ("Fuel spend", fmt(s["fuel_cost"], "₹"), "water_drop"),
                ("Service spend", fmt(s["service_cost"], "₹"), "build"),
            ]:
                with ui.card().classes("flex-1 min-w-40"):
                    with ui.row().classes("items-center gap-2"):
                        ui.icon(icon, color="primary").classes("text-2xl")
                        ui.label(title).classes("text-gray-500 text-sm")
                    ui.label(val).classes("text-2xl font-bold")
        if s["alert"]:
            with ui.row().classes("w-full bg-orange-100 text-orange-900 p-3 rounded items-center"):
                ui.icon("warning"); ui.label(s["alert"])

        with ui.tabs().classes("w-full") as tabs:
            t_rem = ui.tab("Reminders", icon="alarm")
            t_fuel = ui.tab("Fuel", icon="local_gas_station")
            t_svc = ui.tab("Service & expenses", icon="build")
            t_tr = ui.tab("Trends", icon="insights")
        with ui.tab_panels(tabs, value=t_rem).classes("w-full"):
            # ---- Reminders
            with ui.tab_panel(t_rem):
                rems = core.reminders(vid)
                with ui.grid(columns="repeat(auto-fill, minmax(260px, 1fr))").classes("w-full gap-3"):
                    for r in rems:
                        with ui.card():
                            with ui.row().classes("justify-between items-center w-full"):
                                ui.label(r["task"]).classes("font-bold")
                                ui.badge(r["status"], color=STATUS_COLOR[r["status"]])
                            ui.label(f"Last done: {r['last_done']}").classes("text-sm text-gray-500")
                            if r["km_left"] is not None:
                                ui.label(f"{r['km_left']:,.0f} km left" if r["km_left"] >= 0
                                         else f"{-r['km_left']:,.0f} km over").classes("text-sm")
                            if r["days_left"] is not None:
                                ui.label(f"{r['days_left']} days left" if r["days_left"] >= 0
                                         else f"{-r['days_left']} days over").classes("text-sm")
            # ---- Fuel
            with ui.tab_panel(t_fuel):
                with ui.row().classes("items-end gap-3"):
                    fd = ui.input("Date", value=str(date.today())).props("type=date")
                    fo = ui.number("Odometer (km)", value=veh["odometer"])
                    fl = ui.number("Litres", value=0)
                    fp = ui.number("₹ per litre", value=0)

                    def add_fuel():
                        try:
                            core.add_fuel(vid, fd.value, fo.value or 0, fl.value or 0, fp.value or 0)
                        except ValueError as e:
                            ui.notify(str(e), type="negative"); return
                        ui.notify("Fill-up added", type="positive"); body.refresh()
                    ui.button("Add fill-up", icon="add", on_click=add_fuel)
                rows = [{k: ("–" if v is None else v) for k, v in r.items() if k not in ("id", "vehicle_id")}
                        for r in core.fuel_logs(vid)]
                ui.table(rows=rows, columns=[{"name": c, "label": c, "field": c, "align": "left"}
                                             for c in ["date", "odometer", "litres", "price_per_l", "cost", "km", "kmpl", "cost_per_km"]],
                         row_key="date").classes("w-full mt-3")
            # ---- Service
            with ui.tab_panel(t_svc):
                with ui.row().classes("items-end gap-3"):
                    sd = ui.input("Date", value=str(date.today())).props("type=date")
                    so = ui.number("Odometer (km)", value=veh["odometer"])
                    sc = ui.select(core.SERVICE_CATEGORIES, value=core.SERVICE_CATEGORIES[0], label="Category").classes("w-52")
                    sk = ui.number("Cost (₹)", value=0)
                    sn = ui.input("Notes").classes("w-52")

                    def add_service():
                        core.add_service(vid, sd.value, so.value or 0, sc.value, sk.value or 0, sn.value or "")
                        ui.notify("Entry added", type="positive"); body.refresh()
                    ui.button("Add entry", icon="add", on_click=add_service)
                rows = [{k: ("" if v is None else v) for k, v in r.items() if k not in ("id", "vehicle_id")}
                        for r in core.services(vid)]
                ui.table(rows=rows, columns=[{"name": c, "label": c, "field": c, "align": "left"}
                                             for c in ["date", "odometer", "category", "cost", "notes"]],
                         row_key="date").classes("w-full mt-3")
            # ---- Trends
            with ui.tab_panel(t_tr):
                f = [r for r in core.fuel_logs(vid) if r["kmpl"]][::-1]
                if f:
                    ui.echart({"title": {"text": "Mileage trend (km/l)"}, "tooltip": {"trigger": "axis"},
                               "xAxis": {"type": "category", "data": [r["date"] for r in f]},
                               "yAxis": {"type": "value", "scale": True},
                               "series": [{"type": "line", "smooth": True, "data": [r["kmpl"] for r in f]}]}
                              ).classes("w-full h-72")
                m = core.monthly_costs(vid)
                if m:
                    ui.echart({"title": {"text": "Monthly spend (₹)"}, "tooltip": {"trigger": "axis"},
                               "legend": {"bottom": 0},
                               "xAxis": {"type": "category", "data": [r["month"] for r in m]},
                               "yAxis": {"type": "value"},
                               "series": [{"name": "Fuel", "type": "bar", "stack": "t", "data": [r["Fuel"] for r in m]},
                                          {"name": "Service", "type": "bar", "stack": "t", "data": [r["Service"] for r in m]}]}
                              ).classes("w-full h-72")
                if not f and not m:
                    ui.label("Add fuel and service entries to see trends.").classes("text-gray-500")

    with ui.column().classes("w-full max-w-6xl mx-auto p-4 gap-4"):
        body()


ui.run(title="Vehicle Tracker", port=8080, reload=False, favicon="🛵", show=False)
