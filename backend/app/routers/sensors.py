import json
import secrets
from datetime import datetime
from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session
from app.core.config import settings
from app.database import get_db
from app.models import SensorReading, Farm, User, DeviceCommand
from app.schemas import SensorInput, SensorOut, DeviceCommandCreate, DeviceCommandOut
from app.security import get_current_user

router = APIRouter(prefix="/api/sensors", tags=["AgriBrain IoT"])

def check_device(device_id, key):
    binding = settings.device_bindings.get(device_id)
    if not binding or not key or not secrets.compare_digest(key.encode(), binding.key.encode()):
        raise HTTPException(401, "Invalid device credentials")
    return binding

@router.post("/ingest", response_model=SensorOut)
def ingest(data: SensorInput, x_device_key: str | None = Header(default=None), db: Session = Depends(get_db)):
    binding = check_device(data.device_id, x_device_key)
    if data.farm_id is not None and data.farm_id != binding.farm_id:
        raise HTTPException(403, "Device belongs to another farm")
    data.farm_id = binding.farm_id
    if not db.query(Farm).join(User).filter(Farm.id == data.farm_id, User.role == "farmer").with_for_update(of=Farm).first(): raise HTTPException(404, "Farm not found")
    reading = SensorReading(**data.model_dump())
    db.add(reading); db.commit(); db.refresh(reading)
    return reading

@router.get("/latest", response_model=list[SensorOut])
def latest(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    ids = [f.id for f in db.query(Farm).filter(Farm.owner_id == user.id).all()]
    if not ids: return []
    return db.query(SensorReading).filter(SensorReading.farm_id.in_(ids)).order_by(SensorReading.created_at.desc()).limit(100).all()

@router.post("/commands", response_model=DeviceCommandOut)
def create_command(data: DeviceCommandCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role != "farmer": raise HTTPException(403, "Farmer account required")
    binding = settings.device_bindings.get(data.device_id)
    if not binding or not db.query(Farm).filter_by(id=binding.farm_id, owner_id=user.id).first():
        raise HTTPException(404, "Device not assigned to your farm")
    if data.command not in {"PUMP_ON","PUMP_OFF","VALVE_OPEN","VALVE_CLOSE"}:
        raise HTTPException(422, "Unknown device command")
    cmd = DeviceCommand(device_id=data.device_id, command=data.command,
                        payload=json.dumps(data.payload), created_by=user.id)
    db.add(cmd); db.commit(); db.refresh(cmd)
    return cmd

@router.get("/devices/{device_id}/commands")
def poll_commands(device_id: str, x_device_key: str | None = Header(default=None), db: Session = Depends(get_db)):
    binding = check_device(device_id, x_device_key)
    farm = db.get(Farm, binding.farm_id)
    if not farm: raise HTTPException(404, "Farm not found")
    rows = db.query(DeviceCommand).filter_by(device_id=device_id, created_by=farm.owner_id, status="pending").order_by(DeviceCommand.created_at.asc()).limit(10).all()
    result=[]
    for row in rows:
        row.status="sent"
        result.append({"id":row.id,"command":row.command,"payload":json.loads(row.payload or "{}")})
    db.commit()
    return {"commands":result}

@router.post("/devices/{device_id}/commands/{command_id}/ack")
def acknowledge(device_id: str, command_id: int, x_device_key: str | None = Header(default=None), db: Session = Depends(get_db)):
    check_device(device_id, x_device_key)
    row=db.query(DeviceCommand).filter_by(id=command_id,device_id=device_id).first()
    if not row: raise HTTPException(404,"Command not found")
    row.status="acknowledged"; row.acknowledged_at=datetime.utcnow(); db.commit()
    return {"status":"acknowledged","command_id":command_id}
