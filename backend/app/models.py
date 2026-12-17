from datetime import datetime
from sqlalchemy import String, Float, Integer, DateTime, ForeignKey, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base

class Factory(Base):
    __tablename__ = "factories"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    location: Mapped[str] = mapped_column(String(200), default="Not specified")
    industry: Mapped[str] = mapped_column(String(100), default="Manufacturing")
    is_active: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    machines = relationship("Machine", back_populates="factory", cascade="all, delete-orphan")

class Machine(Base):
    __tablename__ = "machines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(160), index=True)
    machine_type: Mapped[str] = mapped_column(String(100), default="General")
    factory_id: Mapped[int] = mapped_column(ForeignKey("factories.id"))
    status: Mapped[str] = mapped_column(String(30), default="active")
    rated_power_kw: Mapped[float] = mapped_column(Float, default=0)
    factory = relationship("Factory", back_populates="machines")
    records = relationship("EnergyRecord", back_populates="machine", cascade="all, delete-orphan")

class EnergyRecord(Base):
    __tablename__ = "energy_records"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    machine_id: Mapped[int] = mapped_column(ForeignKey("machines.id"), index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, index=True)
    energy_kwh: Mapped[float] = mapped_column(Float)
    water_liters: Mapped[float] = mapped_column(Float, default=0)
    fuel_liters: Mapped[float] = mapped_column(Float, default=0)
    production_units: Mapped[float] = mapped_column(Float, default=0)
    temperature_c: Mapped[float] = mapped_column(Float, default=0)
    operating_hours: Mapped[float] = mapped_column(Float, default=0)
    shift: Mapped[str] = mapped_column(String(40), default="Unknown")
    source: Mapped[str] = mapped_column(String(40), default="csv")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    machine = relationship("Machine", back_populates="records")

class Alert(Base):
    __tablename__ = "alerts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    factory_id: Mapped[int] = mapped_column(ForeignKey("factories.id"))
    severity: Mapped[str] = mapped_column(String(30), default="medium")
    title: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class UploadedFile(Base):
    __tablename__ = "uploaded_files"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    file_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    filename: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(30), default="processing")
    records_imported: Mapped[int] = mapped_column(Integer, default=0)
    duplicate_records: Mapped[int] = mapped_column(Integer, default=0)
    rejected_rows: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
