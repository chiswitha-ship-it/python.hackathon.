import streamlit as st, pandas as pd
from datetime import date
import core
core.init_db()
st.set_page_config(page_title="Vehicle Tracker", page_icon="🛵", layout="wide")
st.title("🛵 Vehicle Service & Mileage Tracker")

with st.sidebar:
    st.header("Vehicle")
    vs = core.list_vehicles()
    if not vs and st.button("Load demo data"):
        core.seed_demo(); st.rerun()
    with st.expander("➕ Add vehicle", expanded=not vs):
        with st.form("addv", clear_on_submit=True):
            n = st.text_input("Nickname"); k = st.selectbox("Type", ["bike", "car"])
            mm = st.text_input("Make & model"); y = st.number_input("Year", 1990, 2100, 2020)
            fu = st.selectbox("Fuel", ["Petrol", "Diesel", "CNG", "Electric"]); o = st.number_input("Odometer (km)", 0.0)
            if st.form_submit_button("Save") and n:
                core.add_vehicle(n, k, mm, int(y), fu, o); st.rerun()
    if not vs: st.stop()
    v = st.selectbox("Select", vs, format_func=lambda x: f"{x['name']} ({x['kind']})")
    vid = core.get_vehicle(v["id"])["id"]
    st.metric("Odometer", f"{core.get_vehicle(vid)['odometer']:,.0f} km")

s = core.summary(vid)
c = st.columns(4)
c[0].metric("Avg mileage", f"{s['avg_kmpl']} km/l" if s["avg_kmpl"] else "–")
c[1].metric("Cost per km", f"₹{s['cost_per_km']}" if s["cost_per_km"] else "–")
c[2].metric("Fuel spend", f"₹{s['fuel_cost']:,.0f}")
c[3].metric("Service spend", f"₹{s['service_cost']:,.0f}")
if s["alert"]: st.warning(s["alert"])

t1, t2, t3, t4 = st.tabs(["⏰ Reminders", "⛽ Fuel", "🔧 Service & expenses", "📊 Trends"])
with t1:
    rem = pd.DataFrame(core.reminders(vid))
    st.dataframe(rem, width="stretch", hide_index=True)
with t2:
    with st.form("fuel", clear_on_submit=True):
        a, b, c2, d = st.columns(4)
        fd = a.date_input("Date", date.today()); fo = b.number_input("Odometer (km)", 0.0)
        fl = c2.number_input("Litres", 0.0); fp = d.number_input("₹ per litre", 0.0)
        if st.form_submit_button("Add fill-up"):
            try: core.add_fuel(vid, fd, fo, fl, fp); st.rerun()
            except ValueError as e: st.error(str(e))
    st.dataframe(pd.DataFrame(core.fuel_logs(vid)).drop(columns=["id", "vehicle_id"], errors="ignore"),
                 width="stretch", hide_index=True)
with t3:
    with st.form("svc", clear_on_submit=True):
        a, b, c2, d = st.columns(4)
        sd = a.date_input("Date", date.today(), key="sd"); so = b.number_input("Odometer (km)", 0.0, key="so")
        sc = c2.selectbox("Category", core.SERVICE_CATEGORIES); sk = d.number_input("Cost (₹)", 0.0)
        sn = st.text_input("Notes")
        if st.form_submit_button("Add entry"):
            core.add_service(vid, sd, so, sc, sk, sn); st.rerun()
    st.dataframe(pd.DataFrame(core.services(vid)).drop(columns=["id", "vehicle_id"], errors="ignore"),
                 width="stretch", hide_index=True)
with t4:
    f = [r for r in core.fuel_logs(vid) if r["kmpl"]][::-1]
    if f: st.subheader("Mileage trend (km/l)"); st.line_chart(pd.DataFrame(f).set_index("date")["kmpl"])
    m = core.monthly_costs(vid)
    if m: st.subheader("Monthly spend (₹)"); st.bar_chart(pd.DataFrame(m).set_index("month"))
