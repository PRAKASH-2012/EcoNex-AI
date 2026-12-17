import os, csv, io, logging, hashlib
from datetime import datetime
from pathlib import Path
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
from fastapi.responses import HTMLResponse
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from dotenv import load_dotenv
from .database import Base, engine, get_db, ensure_schema
from .models import Factory, Machine, EnergyRecord, Alert, UploadedFile
from .schemas import FactoryCreate, FactoryOut, MachineCreate, MachineOut, RecordCreate
from .services import create_record, ensure_factory_machine
from .ml_engine import forecast_energy, detect_anomalies, recommendations, carbon_forecast, optimization_analysis, sustainability_metrics
from .auth import create_token, require_user

load_dotenv()
Base.metadata.create_all(bind=engine)
ensure_schema(engine)
app = FastAPI(title="EcoMind AI API", version="1.0.0",
              description="Industrial energy, resource and sustainability analytics prototype")

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"

@app.get("/api/health")
def health():
    return {"status": "ok", "application": "EcoMind AI"}

@app.post("/api/auth/login")
def login(payload: dict):
    username = str(payload.get("username", "")).strip()
    password = str(payload.get("password", "")).strip()
    if not username or not password:
        raise HTTPException(400, "Username and password are required")
    role = "admin" if username.lower() in {"admin", "administrator"} else "factory_manager"
    demo_password = os.getenv("DEMO_PASSWORD", "ecomind")
    if password != demo_password:
        raise HTTPException(401, "Invalid credentials")
    return {"access_token": create_token(username, role), "token_type": "bearer", "role": role, "username": username}

@app.get("/api/factories", response_model=list[FactoryOut])
def list_factories(db: Session = Depends(get_db)):
    return db.scalars(select(Factory).order_by(Factory.name)).all()

@app.post("/api/factories", response_model=FactoryOut)
def add_factory(payload: FactoryCreate, db: Session = Depends(get_db)):
    if db.scalar(select(Factory).where(Factory.name == payload.name)):
        raise HTTPException(409, "Factory already exists")
    item = Factory(name=payload.name, location=payload.location)
    db.add(item); db.commit(); db.refresh(item)
    return item

@app.get("/api/machines", response_model=list[MachineOut])
def list_machines(factory_id: int | None = None, db: Session = Depends(get_db)):
    query = select(Machine).order_by(Machine.name)
    if factory_id:
        query = query.where(Machine.factory_id == factory_id)
    return db.scalars(query).all()

@app.post("/api/machines", response_model=MachineOut)
def add_machine(payload: MachineCreate, db: Session = Depends(get_db)):
    if not db.get(Factory, payload.factory_id):
        raise HTTPException(404, "Factory not found")
    item = Machine(**payload.model_dump())
    db.add(item); db.commit(); db.refresh(item)
    return item

@app.post("/api/records")
def add_record(payload: RecordCreate, db: Session = Depends(get_db)):
    if not db.get(Machine, payload.machine_id):
        raise HTTPException(404, "Machine not found")
    item = EnergyRecord(**payload.model_dump(), source="manual")
    db.add(item); db.commit()
    return {"message": "Record saved", "record_id": item.id}

@app.post("/api/upload")
async def upload_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(400, "Please upload a CSV file")
    raw = await file.read()
    file_hash = hashlib.sha256(raw).hexdigest()
    try:
        existing_upload = db.scalar(select(UploadedFile).where(UploadedFile.file_hash == file_hash))
        if existing_upload:
            raise HTTPException(409, "This file has already been uploaded and analysed. Please select a new CSV file.")

        text = raw.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        rows = list(reader)
        fieldnames = list(rows[0].keys()) if rows else []
        required = {"timestamp", "factory_name", "machine_name", "energy_kwh"}
        if not fieldnames or not required.issubset(set(fieldnames)):
            raise HTTPException(400, f"Required columns: {', '.join(sorted(required))}")
        quality_errors = []
        parsed_rows = []
        for row_number, row in enumerate(rows, start=2):
            try:
                parsed = {
                    "timestamp": datetime.fromisoformat(str(row["timestamp"]).strip().replace("Z", "+00:00")).replace(tzinfo=None),
                    "factory_name": str(row["factory_name"]).strip(),
                    "machine_name": str(row["machine_name"]).strip(),
                    "energy_kwh": float(row["energy_kwh"]),
                    "water_liters": float(row.get("water_liters") or 0),
                    "fuel_liters": float(row.get("fuel_liters") or 0),
                    "production_units": float(row.get("production_units") or 0),
                    "temperature_c": float(row.get("temperature_c") or 0),
                    "operating_hours": float(row.get("operating_hours") or 0),
                    "shift": str(row.get("shift") or "Unknown")
                }
                if not parsed["factory_name"] or not parsed["machine_name"] or min(parsed["energy_kwh"], parsed["water_liters"], parsed["fuel_liters"], parsed["production_units"], parsed["operating_hours"]) < 0:
                    raise ValueError("Names must be present and numeric usage cannot be negative")
                parsed_rows.append((row_number, parsed))
            except (ValueError, TypeError, KeyError) as exc:
                quality_errors.append({"row": row_number, "error": str(exc)})
        if quality_errors:
            raise HTTPException(400, {"message": "CSV validation failed", "rejected_rows": quality_errors})
        if not parsed_rows:
            raise HTTPException(400, "CSV contains no valid data rows")

        reservation = UploadedFile(file_hash=file_hash, filename=file.filename,
                                   status="processing", records_imported=0,
                                   duplicate_records=0, rejected_rows=0)
        db.add(reservation)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "This file has already been uploaded and analysed. Please select a new CSV file.")

        count = 0
        duplicate_count = 0
        try:
            for row_number, parsed in parsed_rows:
                factory, machine = ensure_factory_machine(db, parsed["factory_name"], parsed["machine_name"])
                duplicate = db.scalar(
                    select(EnergyRecord).where(
                        EnergyRecord.machine_id == machine.id,
                        EnergyRecord.timestamp == parsed["timestamp"],
                        EnergyRecord.energy_kwh == parsed["energy_kwh"],
                        EnergyRecord.water_liters == parsed["water_liters"],
                        EnergyRecord.fuel_liters == parsed["fuel_liters"],
                        EnergyRecord.production_units == parsed["production_units"],
                        EnergyRecord.operating_hours == parsed["operating_hours"],
                        EnergyRecord.shift == parsed["shift"],
                    )
                )
                if duplicate:
                    duplicate_count += 1
                    continue
                db.add(EnergyRecord(
                    machine_id=machine.id, timestamp=parsed["timestamp"],
                    energy_kwh=parsed["energy_kwh"], water_liters=parsed["water_liters"],
                    fuel_liters=parsed["fuel_liters"], production_units=parsed["production_units"],
                    temperature_c=parsed["temperature_c"], operating_hours=parsed["operating_hours"],
                    shift=parsed["shift"], source="csv"))
                count += 1
            if count:
                first_factory = db.query(Factory).first()
                if first_factory:
                    db.add(Alert(factory_id=first_factory.id, severity="low",
                                 title="Dataset import completed",
                                 description=f"{count} records imported with {duplicate_count} duplicate rows."))
            reservation.status = "success"
            reservation.records_imported = count
            reservation.duplicate_records = duplicate_count
            reservation.completed_at = datetime.utcnow()
            db.commit()
        except Exception:
            db.rollback()
            failed = db.scalar(select(UploadedFile).where(UploadedFile.file_hash == file_hash))
            if failed:
                db.delete(failed)
                db.commit()
            raise
        return {"message": "Data import completed", "records_imported": count,
                "rejected_rows": [], "quality_errors": 0,
                "duplicate_records": duplicate_count, "file_hash": file_hash}
    except UnicodeDecodeError:
        raise HTTPException(400, "CSV must be UTF-8 encoded")

@app.get("/api/dashboard")
def dashboard(db: Session = Depends(get_db)):
    total_factories = db.query(func.count(Factory.id)).scalar() or 0
    total_machines = db.query(func.count(Machine.id)).scalar() or 0
    rows = db.scalars(select(EnergyRecord).order_by(EnergyRecord.timestamp)).all()
    total_energy = sum(r.energy_kwh for r in rows)
    total_water = sum(r.water_liters for r in rows)
    total_fuel = sum(r.fuel_liters for r in rows)
    total_production = sum(r.production_units for r in rows)
    electricity_factor = float(os.getenv("ELECTRICITY_EMISSION_FACTOR", "0.70"))
    fuel_factor = float(os.getenv("FUEL_EMISSION_FACTOR", "2.68"))
    emissions = total_energy * electricity_factor + total_fuel * fuel_factor
    daily = {}
    for r in rows:
        key = r.timestamp.date().isoformat()
        daily[key] = daily.get(key, 0) + r.energy_kwh
    trend = [{"date": k, "energy_kwh": round(v, 2)} for k, v in sorted(daily.items())]
    active_machines = db.query(func.count(Machine.id)).filter(Machine.status == "active").scalar() or 0
    open_alerts = db.query(func.count(Alert.id)).filter(Alert.status == "open").scalar() or 0
    forecast = forecast_energy(db, 7)
    predicted_energy = round(sum(p["energy_kwh"] for p in forecast.get("predictions", [])), 2)
    sustain = sustainability_metrics(db)
    efficiency = round(total_production / total_energy, 3) if total_energy else 0
    machine_totals = {}
    for r in rows:
        machine_totals[r.machine.name] = machine_totals.get(r.machine.name, 0) + r.energy_kwh
    machine_comparison = [{"machine": k, "energy_kwh": round(v, 2)} for k, v in sorted(machine_totals.items(), key=lambda x: x[1], reverse=True)]
    return {
        "factories": total_factories, "machines": total_machines, "records": len(rows),
        "energy_kwh": round(total_energy, 2), "water_liters": round(total_water, 2),
        "fuel_liters": round(total_fuel, 2), "production_units": round(total_production, 2),
        "emissions_kg_co2e": round(emissions, 2), "active_machines": active_machines,
        "critical_alerts": open_alerts, "predicted_energy_kwh": predicted_energy,
        "energy_efficiency": efficiency, "sustainability": sustain,
        "trend": trend[-30:], "machine_comparison": machine_comparison,
        "data_note": "Figures reflect uploaded/manual prototype data; sample data is illustrative."
    }

@app.get("/api/forecast")
def get_forecast(periods: int = 7, db: Session = Depends(get_db)):
    if periods < 1 or periods > 30:
        raise HTTPException(400, "periods must be between 1 and 30")
    return forecast_energy(db, periods)

@app.get("/api/forecast/{horizon}")
def get_horizon_forecast(horizon: str, periods: int = 7, db: Session = Depends(get_db)):
    if horizon not in {"day", "week", "month"}:
        raise HTTPException(400, "horizon must be day, week or month")
    return forecast_energy(db, periods, horizon)

@app.get("/api/carbon/forecast")
def get_carbon_forecast(periods: int = 7, db: Session = Depends(get_db)):
    return carbon_forecast(db, periods,
        float(os.getenv("ELECTRICITY_EMISSION_FACTOR", "0.70")),
        float(os.getenv("FUEL_EMISSION_FACTOR", "2.68")))

@app.get("/api/optimization")
def get_optimization(db: Session = Depends(get_db)):
    return optimization_analysis(db,
        float(os.getenv("ELECTRICITY_EMISSION_FACTOR", "0.70")),
        float(os.getenv("FUEL_EMISSION_FACTOR", "2.68")))

@app.get("/api/sustainability")
def get_sustainability(db: Session = Depends(get_db)):
    return sustainability_metrics(db)

@app.get("/api/anomalies")
def get_anomalies(db: Session = Depends(get_db)):
    result = detect_anomalies(db)
    for anomaly in result["anomalies"][:10]:
        row = db.get(EnergyRecord, anomaly["record_id"])
        if row and not db.scalar(select(Alert).where(Alert.title == "Energy anomaly detected",
                                                      Alert.description.contains(str(row.id)))):
            db.add(Alert(factory_id=row.machine.factory_id, severity=anomaly["severity"],
                         title="Energy anomaly detected",
                         description=f"Record {row.id}: {row.machine.name} reported {row.energy_kwh:.2f} kWh."))
    db.commit()
    return result

@app.get("/api/recommendations")
def get_recommendations(db: Session = Depends(get_db)):
    return {"recommendations": recommendations(
        db, float(os.getenv("ELECTRICITY_EMISSION_FACTOR", "0.70")),
        float(os.getenv("FUEL_EMISSION_FACTOR", "2.68"))
    )}

@app.get("/api/alerts")
def get_alerts(db: Session = Depends(get_db)):
    items = db.scalars(select(Alert).order_by(Alert.created_at.desc()).limit(50)).all()
    return [{"id": x.id, "severity": x.severity, "title": x.title, "description": x.description,
             "status": x.status, "created_at": x.created_at.isoformat()} for x in items]

@app.post("/api/alerts/{alert_id}/resolve")
def resolve_alert(alert_id: int, db: Session = Depends(get_db)):
    alert = db.get(Alert, alert_id)
    if not alert:
        raise HTTPException(404, "Alert not found")
    alert.status = "resolved"
    db.commit()
    return {"message": "Alert resolved", "alert_id": alert_id}

@app.post("/api/reset")
def reset_all_data(db: Session = Depends(get_db)):
    """Delete all operational data while preserving the application schema."""
    counts = {
        "alerts": db.query(Alert).count(),
        "records": db.query(EnergyRecord).count(),
        "machines": db.query(Machine).count(),
        "factories": db.query(Factory).count(),
        "uploads": db.query(UploadedFile).count(),
    }
    db.query(Alert).delete(synchronize_session=False)
    db.query(EnergyRecord).delete(synchronize_session=False)
    db.query(Machine).delete(synchronize_session=False)
    db.query(Factory).delete(synchronize_session=False)
    db.query(UploadedFile).delete(synchronize_session=False)
    db.commit()
    logging.getLogger("ecomind").info("All operational data cleared: %s", counts)
    return {"message": "All EcoMind data cleared successfully", "deleted": counts}

@app.get("/api/records/recent")
def recent_records(limit: int = 20, factory_id: int | None = None,
                   machine_id: int | None = None, db: Session = Depends(get_db)):
    limit = max(1, min(limit, 100))
    query = select(EnergyRecord).order_by(EnergyRecord.timestamp.desc())
    if machine_id:
        query = query.where(EnergyRecord.machine_id == machine_id)
    elif factory_id:
        query = query.join(Machine).where(Machine.factory_id == factory_id)
    rows = db.scalars(query.limit(limit)).all()
    return [{"id": r.id, "machine": r.machine.name, "factory": r.machine.factory.name,
             "timestamp": r.timestamp.isoformat(), "energy_kwh": r.energy_kwh,
             "water_liters": r.water_liters, "production_units": r.production_units} for r in rows]

@app.get("/api/export/csv")
def export_csv(db: Session = Depends(get_db)):
    rows = db.scalars(select(EnergyRecord).order_by(EnergyRecord.timestamp.desc())).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["timestamp", "factory_name", "machine_name", "energy_kwh", "water_liters",
                     "fuel_liters", "production_units", "temperature_c", "operating_hours", "shift"])
    for r in rows:
        writer.writerow([r.timestamp.isoformat(), r.machine.factory.name, r.machine.name, r.energy_kwh,
                         r.water_liters, r.fuel_liters, r.production_units, r.temperature_c,
                         r.operating_hours, r.shift])
    output.seek(0)
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=ecomind-report.csv"})

if FRONTEND.exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND)), name="assets")

@app.get("/", response_class=HTMLResponse)
def home():
    index = FRONTEND / "index.html"
    if index.exists():
        return index.read_text(encoding="utf-8")
    return "<h1>EcoMind AI</h1><p>Frontend files are missing.</p>"
