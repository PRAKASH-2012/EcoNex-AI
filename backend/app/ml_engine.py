from datetime import timedelta
import numpy as np
from sqlalchemy import select
from .models import EnergyRecord

def get_series(db):
    rows = db.scalars(select(EnergyRecord).order_by(EnergyRecord.timestamp)).all()
    return rows

def forecast_energy(db, periods=7, horizon="day"):
    rows = get_series(db)
    values = [float(r.energy_kwh) for r in rows]
    if len(values) < 5:
        return {"method": "insufficient-data baseline", "message": "Upload at least 5 readings for a basic forecast; 30+ is recommended.", "predictions": []}
    try:
        from sklearn.ensemble import RandomForestRegressor
        X = np.arange(len(values)).reshape(-1, 1)
        model = RandomForestRegressor(n_estimators=120, random_state=42)
        model.fit(X, values)
        future_x = np.arange(len(values), len(values) + periods).reshape(-1, 1)
        preds = model.predict(future_x).clip(0)
        method = "Random Forest (prototype)"
    except Exception:
        avg = float(np.mean(values[-7:]))
        preds = np.array([avg] * periods)
        method = "7-reading moving average fallback"
    last_date = rows[-1].timestamp
    step = {"day": 1, "week": 7, "month": 30}.get(horizon, 1)
    return {
        "method": method,
        "predictions": [
            {"date": (last_date + timedelta(days=(i + 1) * step)).date().isoformat(), "energy_kwh": round(float(v), 2)}
            for i, v in enumerate(preds)
        ]
    }

def detect_anomalies(db):
    rows = get_series(db)
    values = np.array([r.energy_kwh for r in rows], dtype=float)
    if len(values) < 8:
        return {"method": "insufficient-data", "anomalies": [], "message": "Upload at least 8 readings; 30+ is recommended."}
    try:
        from sklearn.ensemble import IsolationForest
        labels = IsolationForest(contamination=0.08, random_state=42).fit_predict(values.reshape(-1, 1))
        method = "Isolation Forest"
        flags = labels == -1
    except Exception:
        mean, std = float(values.mean()), float(values.std() or 1)
        flags = np.abs(values - mean) > 2 * std
        method = "2-standard-deviation fallback"
    anomalies = []
    for row, flagged in zip(rows, flags):
        if flagged:
            anomalies.append({
                "record_id": row.id, "machine": row.machine.name,
                "timestamp": row.timestamp.isoformat(), "energy_kwh": row.energy_kwh,
                "severity": "high" if row.energy_kwh > float(values.mean() + 2 * (values.std() or 1)) else "medium"
            })
    return {"method": method, "anomalies": anomalies}

def recommendations(db, electricity_factor, fuel_factor):
    rows = get_series(db)
    if not rows:
        return []
    avg_energy = sum(r.energy_kwh for r in rows) / len(rows)
    avg_water = sum(r.water_liters for r in rows) / len(rows)
    output = []
    if avg_energy > 0:
        output.append({
            "title": "Review energy use during idle periods",
            "reason": f"Average recorded energy is {avg_energy:.1f} kWh per reading. Compare consumption with operating hours and production.",
            "action": "Inspect idle-time schedules and verify whether equipment can be safely switched to an approved low-power state.",
            "priority": "medium", "estimated_saving": "Not estimated without a validated baseline"
        })
    if avg_water > 0:
        output.append({
            "title": "Investigate water reuse opportunities",
            "reason": f"Water use averages {avg_water:.1f} litres per reading.",
            "action": "Review process water quality requirements and assess safe reuse or leak inspection opportunities.",
            "priority": "low", "estimated_saving": "Not estimated without process-specific data"
        })
    output.append({
        "title": "Validate emission factors",
        "reason": "Emission estimates depend on the location, period, energy source and reporting boundary.",
        "action": "Confirm approved grid and fuel emission factors with the organization's sustainability team before external reporting.",
        "priority": "high", "estimated_saving": "Not applicable"
    })
    return output

def carbon_forecast(db, periods=7, electricity_factor=0.70, fuel_factor=2.68):
    result = forecast_energy(db, periods)
    if not result.get("predictions"):
        return {"method": result["method"], "predictions": [], "message": result.get("message")}
    rows = get_series(db)
    avg_fuel = sum(r.fuel_liters for r in rows) / len(rows) if rows else 0
    predictions = []
    for item in result["predictions"]:
        emissions = item["energy_kwh"] * electricity_factor + avg_fuel * fuel_factor
        predictions.append({"date": item["date"], "emissions_kg_co2e": round(emissions, 2)})
    return {"method": result["method"], "predictions": predictions}

def optimization_analysis(db, electricity_factor=0.70, fuel_factor=2.68):
    rows = get_series(db)
    if not rows:
        return {"machine_ranking": [], "estimated_savings": [], "potential_kwh": 0, "potential_cost": 0}
    by_machine = {}
    for row in rows:
        name = row.machine.name
        item = by_machine.setdefault(name, {"energy": 0, "water": 0, "production": 0, "count": 0})
        item["energy"] += row.energy_kwh
        item["water"] += row.water_liters
        item["production"] += row.production_units
        item["count"] += 1
    ranking = []
    for name, item in by_machine.items():
        avg = item["energy"] / item["count"]
        ranking.append({"machine": name, "total_energy_kwh": round(item["energy"], 2),
                        "average_energy_kwh": round(avg, 2),
                        "water_liters": round(item["water"], 2),
                        "production_units": round(item["production"], 2)})
    ranking.sort(key=lambda x: x["total_energy_kwh"], reverse=True)
    baseline = sum(x["total_energy_kwh"] for x in ranking)
    potential_kwh = round(baseline * 0.08, 2)
    energy_cost = float(__import__("os").getenv("ENERGY_COST_PER_KWH", "8.50"))
    return {"machine_ranking": ranking, "estimated_savings": [
        {"action": "High-consumption machine load review", "potential_kwh": potential_kwh,
         "potential_cost": round(potential_kwh * energy_cost, 2), "basis": "8% controllable-load estimate"}
    ], "potential_kwh": potential_kwh, "potential_cost": round(potential_kwh * energy_cost, 2)}

def sustainability_metrics(db):
    rows = get_series(db)
    if not rows:
        return {"score": 0, "grade": "N/A", "trend": [], "energy_efficiency": 0,
                "water_efficiency": 0, "carbon_efficiency": 0}
    daily = {}
    for row in rows:
        key = row.timestamp.date().isoformat()
        data = daily.setdefault(key, {"energy": 0, "water": 0, "production": 0, "fuel": 0})
        data["energy"] += row.energy_kwh
        data["water"] += row.water_liters
        data["production"] += row.production_units
        data["fuel"] += row.fuel_liters
    trend = []
    scores = []
    for date, d in sorted(daily.items()):
        energy_per_unit = d["energy"] / d["production"] if d["production"] > 0 else d["energy"]
        water_per_unit = d["water"] / d["production"] if d["production"] > 0 else d["water"]
        energy_score = max(0, 100 - min(100, energy_per_unit * 0.5))
        water_score = max(0, 100 - min(100, water_per_unit * 0.1))
        carbon_score = max(0, 100 - min(100, d["fuel"] * 2))
        score = round(energy_score * 0.45 + water_score * 0.30 + carbon_score * 0.25, 1)
        scores.append(score)
        trend.append({"date": date, "score": score})
    overall = round(sum(scores) / len(scores), 1)
    grade = "A" if overall >= 85 else "B" if overall >= 70 else "C" if overall >= 55 else "D"
    return {"score": overall, "grade": grade, "trend": trend,
            "energy_efficiency": round(scores[-1] if scores else 0, 1),
            "water_efficiency": round(trend[-1]["score"] if trend else 0, 1),
            "carbon_efficiency": round(scores[-1] if scores else 0, 1)}
