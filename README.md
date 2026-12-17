# EcoMind AI
**AI-Powered Industrial Energy, Resource and Sustainability Optimization System**

An advanced full-stack starter implementation aligned primarily with Innomax / Thermax Theme 5 (AI and ML for Productivity and Sustainability), with supporting capabilities for energy security, decarbonisation and resource conservation.

## Features included
- Responsive black / gold / emerald dashboard
- Factory and machine management APIs
- CSV industrial data upload and validation
- Energy consumption analytics and historical trends
- Energy forecasting (Random Forest when scikit-learn is installed; baseline fallback otherwise)
- Anomaly detection (Isolation Forest when scikit-learn is installed; statistical fallback otherwise)
- Carbon emissions estimation using configurable electricity and fuel emission factors
- Evidence-based rule recommendations
- Alert and report data endpoints
- SQLite by default for easy local setup; PostgreSQL supported through `DATABASE_URL`
- Sample industrial dataset

> This is a working academic prototype. It does not connect to real industrial control systems by default. Simulated/sample data is clearly labelled. Predictions and recommendations are decision-support outputs, not safety-critical instructions.

## Requirements
- Python 3.10+
- VS Code (recommended)
- Internet only for installing Python packages

## Run on Windows
1. Extract the ZIP.
2. Open the `EcoMind_AI` folder in VS Code.
3. Open Terminal and run:

```powershell
cd backend
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload
```

4. Open `http://127.0.0.1:8000`.
5. API documentation: `http://127.0.0.1:8000/docs`.

If `py` is unavailable, use `python` instead.

## Deploy to Vercel
The root `app.py` exposes the FastAPI application to Vercel, and the root
`requirements.txt` lists its deployment dependencies. Keep it synchronized with
`backend/requirements.txt`. A persistent PostgreSQL database is required
because Vercel Functions do not provide durable local SQLite storage.

1. Connect the project to a Neon PostgreSQL resource and ensure `DATABASE_URL`
   is configured for the production environment.
2. Deploy from the project root:

```powershell
npx vercel deploy --prod
```

The database URL and other credentials belong in Vercel Environment Variables,
not in Git. For first-time deployments, configure the database before creating
the production deployment.

Live deployment: https://ecomind-ai-navy.vercel.app

## Run on macOS / Linux
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

## PostgreSQL (optional)
The project runs with SQLite by default. To use PostgreSQL, create a database and set this in `backend/.env`:

```env
DATABASE_URL=postgresql+psycopg://postgres:YOUR_PASSWORD@localhost:5432/ecomind_ai
```

Then install the PostgreSQL driver:
```bash
pip install "psycopg[binary]"
```

## Sample data
Use `sample_data/industrial_energy_sample.csv` from the dashboard's Upload CSV button. It contains illustrative sample readings, not real factory measurements.

Required CSV columns:
- `timestamp` (ISO date/time)
- `factory_name`
- `machine_name`
- `energy_kwh`
- `water_liters`
- `fuel_liters`
- `production_units`
- `temperature_c`
- `operating_hours`
- `shift`

Optional: `electricity_emission_factor` (kg CO2e/kWh), `fuel_emission_factor` (kg CO2e/litre).

## Project structure
```text
EcoMind_AI/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── database.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   ├── services.py
│   │   └── ml_engine.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── sample_data/
│   └── industrial_energy_sample.csv
└── docs/
    └── DEVELOPMENT_PLAN.md
```

## Advanced features
- Daily, weekly and monthly energy forecasting
- Isolation Forest anomaly detection and generated alert records
- Carbon forecast, optimization savings estimates and sustainability scores
- CSV and Excel import with rejected-row quality reporting
- Server-side CSV report export
- Factory, machine, energy, resource and AI intelligence views
- Light/dark themes and responsive desktop/tablet/mobile layouts
- Demo login token endpoint and role labels (`admin`, `factory_manager`)
- SQLite startup compatibility checks for newly introduced schema columns

## API endpoints
Key endpoints include `/api/dashboard`, `/api/forecast/{horizon}`, `/api/anomalies`,
`/api/carbon/forecast`, `/api/optimization`, `/api/sustainability`, `/api/alerts`,
`/api/upload`, `/api/export/csv`, `/api/factories`, `/api/machines`, and `/api/auth/login`.

Demo login:
```powershell
curl.exe -X POST http://127.0.0.1:8000/api/auth/login ^
  -H "Content-Type: application/json" ^
  -d "{\"username\":\"admin\",\"password\":\"ecomind\"}"
```

Set `DEMO_PASSWORD` and `AUTH_SECRET` before deployment.

## Testing
```powershell
cd backend
.venv311\Scripts\python.exe -m pytest -q
```

## Important next steps for a production-grade version
- Replace demo authentication with verified identity, password hashing, JWT/session security and role-based authorization.
- Add tenant/factory-level authorization to every query.
- Integrate authenticated MQTT / industrial gateway ingestion only after OT/security review.
- Calibrate emission factors to the relevant location, grid, fuel type and reporting methodology.
- Validate ML models on representative, time-separated industrial data; report MAE/RMSE and precision/recall.
- Add automated tests, migrations, audit logs, backups, monitoring and deployment secrets management.
