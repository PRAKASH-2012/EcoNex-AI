from datetime import datetime
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .models import Factory, Machine, EnergyRecord

def ensure_factory_machine(db: Session, factory_name: str, machine_name: str):
    factory = db.scalar(select(Factory).where(Factory.name == factory_name))
    if not factory:
        factory = Factory(name=factory_name, location="Imported from dataset")
        db.add(factory)
        db.flush()
    machine = db.scalar(select(Machine).where(Machine.name == machine_name, Machine.factory_id == factory.id))
    if not machine:
        machine = Machine(name=machine_name, machine_type="Imported equipment", factory_id=factory.id)
        db.add(machine)
        db.flush()
    return factory, machine

def create_record(db: Session, data: dict, source="csv"):
    factory, machine = ensure_factory_machine(db, data["factory_name"], data["machine_name"])
    record = EnergyRecord(
        machine_id=machine.id, timestamp=data["timestamp"],
        energy_kwh=data["energy_kwh"], water_liters=data.get("water_liters", 0),
        fuel_liters=data.get("fuel_liters", 0), production_units=data.get("production_units", 0),
        temperature_c=data.get("temperature_c", 0), operating_hours=data.get("operating_hours", 0),
        shift=data.get("shift", "Unknown"), source=source
    )
    db.add(record)
    return record
