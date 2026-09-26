# Smart Power Distribution Monitoring and Predictive Maintenance Platform

A Python FastAPI-based software platform for monitoring power distribution assets and detecting possible maintenance issues using simulated real-time telemetry.

## Features

- Live asset monitoring dashboard
- Real-time telemetry simulation
- Voltage, current, temperature and vibration monitoring
- Automatic power calculation
- Asset health score from 0-100
- Predictive maintenance alerts
- SQLite database for telemetry storage
- REST API endpoints
- FastAPI interactive API documentation
- Asset registry and system logic pages

## Technologies Used

- Python
- FastAPI
- Uvicorn
- Pydantic
- SQLite
- HTML
- CSS
- JavaScript

## Monitored Assets

- TR-001 - Main Transformer
- SW-002 - HV Switchgear
- PANEL-003 - Motor Control Center

## How to Run

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Start the application

```bash
python main.py
```

### 3. Open the dashboard

Open:

http://127.0.0.1:8000

## Available Pages

- `/` - Live Dashboard
- `/assets` - Asset Details
- `/about` - Predictive Maintenance Logic
- `/docs` - FastAPI API Documentation

## Predictive Maintenance Rules

The application checks:

- Voltage: normal range 215V-245V
- Current: warning above 100A
- Temperature: warning above 80°C
- Vibration: warning above 7 mm/s

A health score is calculated based on these conditions. An anomaly is generated when the health score is below 70 or when a monitored value crosses a defined threshold.

## Project Structure

```text
smart-power-distribution-monitoring/
├── main.py
├── requirements.txt
├── README.md
└── .gitignore
```

The SQLite database file `smart_power.db` is created automatically when the application starts and is intentionally excluded from GitHub.
