from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict

class FactoryCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    location: str = Field(default="Not specified", max_length=200)
    industry: str = "Manufacturing"
    is_active: bool = True

class FactoryOut(BaseModel):
    id: int
    name: str
    location: str
    industry: str
    is_active: bool
    model_config = ConfigDict(from_attributes=True)

class MachineCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    machine_type: str = "General"
    factory_id: int

class MachineOut(BaseModel):
    id: int
    name: str
    machine_type: str
    factory_id: int
    model_config = ConfigDict(from_attributes=True)

class RecordCreate(BaseModel):
    machine_id: int
    timestamp: datetime
    energy_kwh: float = Field(ge=0)
    water_liters: float = Field(default=0, ge=0)
    fuel_liters: float = Field(default=0, ge=0)
    production_units: float = Field(default=0, ge=0)
    temperature_c: float = 0
    operating_hours: float = Field(default=0, ge=0)
    shift: str = "Unknown"
