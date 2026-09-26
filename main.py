import asyncio
import random
import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel


DB_PATH = "smart_power.db"

ASSETS = [
    "TR-001",
    "SW-002",
    "PANEL-003",
]


class TelemetryIn(BaseModel):
    asset_id: str
    voltage: float
    current_amps: float
    temperature_c: float
    vibration_mm_s: float


def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS telemetry (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            asset_id TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            voltage REAL NOT NULL,
            current_amps REAL NOT NULL,
            power_watts REAL NOT NULL,
            temperature_c REAL NOT NULL,
            vibration_mm_s REAL NOT NULL,
            health_score REAL NOT NULL,
            anomaly INTEGER NOT NULL,
            message TEXT NOT NULL
        )
        """
    )

    conn.commit()
    conn.close()


def predict_maintenance(
    voltage: float,
    current_amps: float,
    temperature_c: float,
    vibration_mm_s: float,
):
    issues = []

    if voltage < 215 or voltage > 245:
        issues.append("Voltage outside normal range")

    if current_amps > 100:
        issues.append("Overcurrent")

    if temperature_c > 80:
        issues.append("High temperature")

    if vibration_mm_s > 7:
        issues.append("High vibration")

    health_score = 100.0

    if voltage < 215 or voltage > 245:
        health_score -= 15

    if current_amps > 100:
        health_score -= min(25, (current_amps - 100) * 1.0)

    if temperature_c > 80:
        health_score -= min(30, (temperature_c - 80) * 2.0)

    if vibration_mm_s > 7:
        health_score -= min(20, (vibration_mm_s - 7) * 4.0)

    health_score = max(0.0, min(100.0, health_score))

    anomaly = health_score < 70 or len(issues) > 0

    message = "Normal" if not issues else "; ".join(issues)

    return health_score, anomaly, message


def insert_telemetry(
    asset_id: str,
    voltage: float,
    current_amps: float,
    temperature_c: float,
    vibration_mm_s: float,
):
    timestamp = datetime.now(timezone.utc).isoformat()
    power_watts = voltage * current_amps

    health_score, anomaly, message = predict_maintenance(
        voltage=voltage,
        current_amps=current_amps,
        temperature_c=temperature_c,
        vibration_mm_s=vibration_mm_s,
    )

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute(
        """
        INSERT INTO telemetry (
            asset_id,
            timestamp,
            voltage,
            current_amps,
            power_watts,
            temperature_c,
            vibration_mm_s,
            health_score,
            anomaly,
            message
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            asset_id,
            timestamp,
            voltage,
            current_amps,
            power_watts,
            temperature_c,
            vibration_mm_s,
            health_score,
            1 if anomaly else 0,
            message,
        ),
    )

    conn.commit()
    conn.close()

    return {
        "asset_id": asset_id,
        "timestamp": timestamp,
        "voltage": voltage,
        "current_amps": current_amps,
        "power_watts": power_watts,
        "temperature_c": temperature_c,
        "vibration_mm_s": vibration_mm_s,
        "health_score": health_score,
        "anomaly": anomaly,
        "message": message,
    }


async def simulate_assets():
    while True:
        for asset_id in ASSETS:
            voltage = round(random.uniform(210, 250), 2)
            current_amps = round(random.uniform(35, 120), 2)
            temperature_c = round(random.uniform(45, 95), 2)
            vibration_mm_s = round(random.uniform(1, 10), 2)

            insert_telemetry(
                asset_id=asset_id,
                voltage=voltage,
                current_amps=current_amps,
                temperature_c=temperature_c,
                vibration_mm_s=vibration_mm_s,
            )

        await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    task = asyncio.create_task(simulate_assets())
    yield
    task.cancel()


app = FastAPI(
    title="Smart Power Distribution Monitoring and Predictive Maintenance Platform",
    lifespan=lifespan,
)


# ==========================================
# FRONTEND: HTML Templates
# ==========================================

STYLES = """
    <style>
        body { margin: 0; font-family: Arial, sans-serif; background: #0f172a; color: #e5e7eb; }
        header { padding: 24px; background: #111827; border-bottom: 1px solid #374151; }
        h1 { margin: 0; font-size: 28px; }
        p.subtext { margin: 8px 0 0; color: #9ca3af; }
        nav { background: #1f2937; padding: 15px 24px; display: flex; gap: 25px; border-bottom: 1px solid #374151; }
        nav a { color: #60a5fa; text-decoration: none; font-weight: bold; font-size: 16px; }
        nav a:hover { color: #93c5fd; text-decoration: underline; }
        main { padding: 24px; display: grid; gap: 24px; }
        section { background: #111827; border: 1px solid #374151; border-radius: 12px; padding: 18px; }
        h2 { margin-top: 0; font-size: 20px; color: #f8fafc; }
        table { width: 100%; border-collapse: collapse; }
        th, td { padding: 10px 8px; border-bottom: 1px solid #374151; text-align: left; font-size: 14px; }
        th { color: #93c5fd; }
        .good { color: #4ade80; font-weight: bold; }
        .warning { color: #facc15; font-weight: bold; }
        .bad { color: #f87171; font-weight: bold; }
        .cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px; }
        .card { background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 20px; }
        .card h3 { margin-top: 0; color: #60a5fa; }
        .card p { color: #cbd5e1; line-height: 1.6; }
        ul { line-height: 1.8; color: #cbd5e1; }
    </style>
"""

NAVBAR = """
    <nav>
        <a href="/assets">🏭 Asset Details</a>
        <a href="/">📊 Live Dashboard</a>
        <a href="/about">🧠 How It Works</a>
        <a href="/docs" target="_blank">⚙️ API Docs</a>
    </nav>
"""

INDEX_HTML = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Dashboard - Smart Power Platform</title>
    {STYLES}
</head>
<body>
    <header>
        <h1>Smart Power Distribution Monitoring</h1>
        <p class="subtext">Predictive Maintenance Starter Platform</p>
    </header>
    {NAVBAR}
    <main>
        <section>
            <h2>Latest Asset Status</h2>
            <table>
                <thead>
                    <tr>
                        <th>Asset</th><th>Time</th><th>Voltage</th><th>Current</th>
                        <th>Power</th><th>Temp</th><th>Vibration</th><th>Health</th><th>Status</th>
                    </tr>
                </thead>
                <tbody id="latest-table"></tbody>
            </table>
        </section>
        <section>
            <h2>Predictive Maintenance Alerts</h2>
            <table>
                <thead>
                    <tr><th>Asset</th><th>Time</th><th>Health</th><th>Message</th></tr>
                </thead>
                <tbody id="alerts-table"></tbody>
            </table>
        </section>
    </main>
    <script>
        function healthClass(score) {{
            if (score >= 80) return "good";
            if (score >= 60) return "warning";
            return "bad";
        }}
        async function loadLatest() {{
            const response = await fetch("/api/telemetry/latest");
            const rows = await response.json();
            const tbody = document.getElementById("latest-table");
            tbody.innerHTML = "";
            rows.forEach((item) => {{
                const tr = document.createElement("tr");
                tr.innerHTML = `
                    <td>${{item.asset_id}}</td>
                    <td>${{new Date(item.timestamp).toLocaleString()}}</td>
                    <td>${{item.voltage.toFixed(2)}} V</td>
                    <td>${{item.current_amps.toFixed(2)}} A</td>
                    <td>${{(item.power_watts / 1000).toFixed(2)}} kW</td>
                    <td>${{item.temperature_c.toFixed(2)}} °C</td>
                    <td>${{item.vibration_mm_s.toFixed(2)}} mm/s</td>
                    <td class="${{healthClass(item.health_score)}}">${{item.health_score.toFixed(1)}}</td>
                    <td>${{item.message}}</td>
                `;
                tbody.appendChild(tr);
            }});
        }}
        async function loadAlerts() {{
            const response = await fetch("/api/alerts");
            const rows = await response.json();
            const tbody = document.getElementById("alerts-table");
            tbody.innerHTML = "";
            rows.forEach((item) => {{
                const tr = document.createElement("tr");
                tr.innerHTML = `
                    <td>${{item.asset_id}}</td>
                    <td>${{new Date(item.timestamp).toLocaleString()}}</td>
                    <td class="${{healthClass(item.health_score)}}">${{item.health_score.toFixed(1)}}</td>
                    <td>${{item.message}}</td>
                `;
                tbody.appendChild(tr);
            }});
        }}
        loadLatest();
        loadAlerts();
        setInterval(() => {{ loadLatest(); loadAlerts(); }}, 5000);
    </script>
</body>
</html>"""

ASSETS_HTML = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8" />
    <title>Assets - Smart Power Platform</title>
    {STYLES}
</head>
<body>
    <header>
        <h1>Asset Registry</h1>
        <p class="subtext">Monitored Power Distribution Equipment</p>
    </header>
    {NAVBAR}
    <main>
        <div class="cards">
            <div class="card">
                <h3>🔌 TR-001 (Main Transformer)</h3>
                <p><strong>Location:</strong> Substation Alpha</p>
                <p><strong>Capacity:</strong> 500 kVA</p>
                <p><strong>Criticality:</strong> High</p>
                <p><strong>Sensors:</strong> Winding Temperature, Oil Level, Vibration, Voltage/Current CTs.</p>
            </div>
            <div class="card">
                <h3>⚡ SW-002 (HV Switchgear)</h3>
                <p><strong>Location:</strong> Distribution Room B</p>
                <p><strong>Capacity:</strong> 11kV Bus</p>
                <p><strong>Criticality:</strong> High</p>
                <p><strong>Sensors:</strong> Partial Discharge, Ambient Temp, Tripping Coil Current.</p>
            </div>
            <div class="card">
                <h3>🔋 PANEL-003 (Motor Control Center)</h3>
                <p><strong>Location:</strong> Factory Floor 1</p>
                <p><strong>Capacity:</strong> 400V LV Panel</p>
                <p><strong>Criticality:</strong> Medium</p>
                <p><strong>Sensors:</strong> Busbar Temperature, Harmonic Distortion, Power Factor.</p>
            </div>
        </div>
    </main>
</body>
</html>"""

ABOUT_HTML = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8" />
    <title>About - Smart Power Platform</title>
    {STYLES}
</head>
<body>
    <header>
        <h1>Predictive Maintenance Logic</h1>
        <p class="subtext">How the platform detects anomalies and calculates health</p>
    </header>
    {NAVBAR}
    <main>
        <section>
            <h2>System Architecture</h2>
            <p>This platform ingests real-time telemetry data from IoT edge gateways via REST APIs or MQTT. The data is processed instantly to calculate a dynamic <strong>Health Score (0-100)</strong>.</p>
        </section>

        <section>
            <h2>Threshold Rules</h2>
            <ul>
                <li><strong>Voltage:</strong> Must remain between 215V and 245V.</li>
                <li><strong>Current:</strong> Triggers warning if exceeding 100A (Overcurrent).</li>
                <li><strong>Temperature:</strong> Triggers warning if exceeding 80°C (Thermal Overload).</li>
                <li><strong>Vibration:</strong> Triggers warning if exceeding 7 mm/s (Mechanical Wear).</li>
            </ul>
        </section>
    </main>
</body>
</html>"""


@app.get("/", response_class=HTMLResponse)
def dashboard():
    return INDEX_HTML


@app.get("/assets", response_class=HTMLResponse)
def assets_page():
    return ASSETS_HTML


@app.get("/about", response_class=HTMLResponse)
def about_page():
    return ABOUT_HTML


@app.post("/api/telemetry")
def create_telemetry(payload: TelemetryIn):
    return insert_telemetry(
        asset_id=payload.asset_id,
        voltage=payload.voltage,
        current_amps=payload.current_amps,
        temperature_c=payload.temperature_c,
        vibration_mm_s=payload.vibration_mm_s,
    )


@app.get("/api/telemetry/latest")
def latest_telemetry():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT * FROM telemetry WHERE id IN (SELECT MAX(id) FROM telemetry GROUP BY asset_id) ORDER BY asset_id"
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


@app.get("/api/alerts")
def alerts():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT * FROM telemetry WHERE anomaly = 1 ORDER BY id DESC LIMIT 50"
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
