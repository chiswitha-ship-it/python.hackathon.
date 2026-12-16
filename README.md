# Vehicle Service & Mileage Tracker (Streamlit)

Keep a bike or car healthy and cheap to run: service reminders (by km and days), fuel log with
mileage (km/l) and cost per km, expense tracking, monthly spend and a mileage-drop alert.

## Run
    pip install -r requirements.txt
    streamlit run streamlit_app.py      # http://localhost:8501
    python nicegui_app.py               # NiceGUI interface -> http://localhost:8080
    python test_core.py                 # optional logic test

Data is stored in `data/vehicle.db`. Use "Load demo data" in the sidebar to try sample entries.

## Notes
- Mileage uses the full-tank method: km since previous fill-up / litres in this fill-up.
- A reminder counts as done when you log a service with the same category name as the task.
- Change service intervals in `DEFAULT_RULES` in `core.py`.

- Two interfaces share the same `core.py` and `data/vehicle.db`: `streamlit_app.py` and `nicegui_app.py`.
