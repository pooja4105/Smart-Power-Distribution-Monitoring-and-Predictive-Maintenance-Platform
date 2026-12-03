# backend.py
# Run: python backend.py

import asyncio
import random
import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

DB_PATH = "smart_power.db"
MODEL_PATH = "model.joblib"

ASSETS = [
    "TR-001", "TR-002", "TR-003",
    "SW-001", "SW-002", "SW-003",
    "MCC-001", "MCC-002", "MCC-003",
]

ASSET_PROFILES = {
    "TR": {
        "healthy": {"voltage": (218, 242), "current": (40, 90), "temp": (55, 78), "vib": (1, 4)},
        "faults": ["overheat", "overcurrent", "vibration", "voltage"],
    },
    "SW": {
        "healthy": {"voltage": (218, 242), "current": (30, 80), "temp": (40, 65), "vib": (1, 3)},
        "faults": ["vibration", "overcurrent", "voltage"],
    },
    "MCC": {
        "healthy": {"voltage": (218, 242), "current": (20, 70), "temp": (45, 70), "vib": (2, 6)},
        "faults": ["overcurrent", "overheat", "voltage"],
    },
}

# Counts every 5-second simulation round (1 cycle = 9 new records)
CYCLE = 0


def asset_type(asset_id):
    return asset_id.split("-")[0]


# ---------- Load the Random Forest AI model ----------
ML_MODEL = None
try:
    import joblib
    ML_MODEL = joblib.load(MODEL_PATH)
    print("✅ Random Forest model loaded")
except Exception:
    print("⚠️ model.joblib not found. Run: python train_model.py")


class TelemetryIn(BaseModel):
    asset_id: str
    voltage: float
    current_amps: float
    temperature_c: float
    vibration_mm_s: float


def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS telemetry (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            asset_id TEXT NOT NULL, timestamp TEXT NOT NULL,
            voltage REAL NOT NULL, current_amps REAL NOT NULL, power_watts REAL NOT NULL,
            temperature_c REAL NOT NULL, vibration_mm_s REAL NOT NULL,
            health_score REAL NOT NULL, anomaly INTEGER NOT NULL,
            ml_risk REAL NOT NULL DEFAULT 0,
            cycle INTEGER NOT NULL DEFAULT 0,
            message TEXT NOT NULL
        )
    """)
    # Upgrade older databases automatically
    cols = [row[1] for row in cursor.execute("PRAGMA table_info(telemetry)")]
    if "ml_risk" not in cols:
        cursor.execute("ALTER TABLE telemetry ADD COLUMN ml_risk REAL NOT NULL DEFAULT 0")
    if "cycle" not in cols:
        cursor.execute("ALTER TABLE telemetry ADD COLUMN cycle INTEGER NOT NULL DEFAULT 0")
    conn.commit()
    conn.close()


def predict_maintenance(voltage, current_amps, temperature_c, vibration_mm_s):
    issues = []
    if voltage < 215 or voltage > 245: issues.append("Voltage outside normal range")
    if current_amps > 100: issues.append("Overcurrent")
    if temperature_c > 80: issues.append("High temperature")
    if vibration_mm_s > 7: issues.append("High vibration")

    health_score = 100.0
    if voltage < 215 or voltage > 245: health_score -= 15
    if current_amps > 100: health_score -= min(25, (current_amps - 100) * 1.0)
    if temperature_c > 80: health_score -= min(30, (temperature_c - 80) * 2.0)
    if vibration_mm_s > 7: health_score -= min(20, (vibration_mm_s - 7) * 4.0)

    health_score = max(0.0, min(100.0, health_score))
    anomaly = health_score < 70 or len(issues) > 0
    message = "Normal" if not issues else "; ".join(issues)
    return health_score, anomaly, message


def ml_failure_risk(voltage, current_amps, temperature_c, vibration_mm_s):
    if ML_MODEL is None:
        return 0.0
    proba = ML_MODEL.predict_proba(
        [[voltage, current_amps, temperature_c, vibration_mm_s]]
    )
    return round(float(proba[0][1]) * 100, 1)


def insert_telemetry(asset_id, voltage, current_amps, temperature_c, vibration_mm_s, cycle=None):
    global CYCLE
    if cycle is None:
        cycle = CYCLE

    timestamp = datetime.now(timezone.utc).isoformat()
    power_watts = voltage * current_amps
    health_score, anomaly, message = predict_maintenance(
        voltage, current_amps, temperature_c, vibration_mm_s
    )
    ml_risk = ml_failure_risk(voltage, current_amps, temperature_c, vibration_mm_s)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO telemetry (
            asset_id, timestamp, voltage, current_amps, power_watts,
            temperature_c, vibration_mm_s, health_score, anomaly, ml_risk, cycle, message
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        asset_id, timestamp, voltage, current_amps, power_watts,
        temperature_c, vibration_mm_s, health_score,
        1 if anomaly else 0, ml_risk, cycle, message
    ))
    conn.commit()
    conn.close()

    return {
        "asset_id": asset_id, "timestamp": timestamp, "voltage": voltage,
        "current_amps": current_amps, "power_watts": power_watts,
        "temperature_c": temperature_c, "vibration_mm_s": vibration_mm_s,
        "health_score": health_score, "anomaly": anomaly,
        "ml_risk": ml_risk, "cycle": cycle, "message": message
    }


async def simulate_assets():
    global CYCLE
    while True:
        CYCLE += 1                      # new 5-second round starts
        for asset_id in ASSETS:
            profile = ASSET_PROFILES[asset_type(asset_id)]
            h = profile["healthy"]

            voltage = round(random.uniform(*h["voltage"]), 2)
            current_amps = round(random.uniform(*h["current"]), 2)
            temperature_c = round(random.uniform(*h["temp"]), 2)
            vibration_mm_s = round(random.uniform(*h["vib"]), 2)

            if random.random() >= 0.80:
                fault = random.choice(profile["faults"])
                if fault == "overcurrent":
                    current_amps = round(random.uniform(105, 130), 2)
                elif fault == "overheat":
                    temperature_c = round(random.uniform(85, 100), 2)
                elif fault == "vibration":
                    vibration_mm_s = round(random.uniform(7.5, 11), 2)
                else:
                    voltage = round(random.uniform(200, 214), 2)

            insert_telemetry(
                asset_id=asset_id,
                voltage=voltage,
                current_amps=current_amps,
                temperature_c=temperature_c,
                vibration_mm_s=vibration_mm_s,
                cycle=CYCLE,            # tag all 9 records of this round
            )

        await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    task = asyncio.create_task(simulate_assets())
    yield
    task.cancel()


app = FastAPI(title="Smart Power API + Random Forest", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/api/telemetry")
def create_telemetry(payload: TelemetryIn):
    return insert_telemetry(
        payload.asset_id, payload.voltage, payload.current_amps,
        payload.temperature_c, payload.vibration_mm_s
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


@app.get("/api/telemetry/feed")
def telemetry_feed():
    """Last 5 cycles (each cycle = one 5-second batch of new records)."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("""
        SELECT * FROM telemetry
        WHERE cycle > 0
          AND cycle >= (SELECT MAX(cycle) FROM telemetry) - 4
        ORDER BY cycle DESC, id ASC
    """).fetchall()
    conn.close()
    return [dict(row) for row in rows]


@app.get("/api/alerts")
def alerts():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT * FROM telemetry WHERE anomaly = 1 OR ml_risk >= 70 ORDER BY id DESC LIMIT 500"
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)