from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum
import datetime

app = FastAPI(title="Logistics API")

class CarrierStatus(str, Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    SUSPENDED = "SUSPENDED"

class ShiftEnum(str, Enum):
    MORNING = "MORNING"
    AFTERNOON = "AFTERNOON"
    NIGHT = "NIGHT"

class CarrierBase(BaseModel):
    code: str
    name: str = Field(..., min_length=3)
    max_weight_capacity: int = Field(..., gt=0)
    status: CarrierStatus

class CarrierCreate(CarrierBase):
    pass

class CarrierUpdate(BaseModel):
    code: Optional[str] = None
    name: Optional[str] = Field(None, min_length=3)
    max_weight_capacity: Optional[int] = Field(None, gt=0)
    status: Optional[CarrierStatus] = None

class Carrier(CarrierBase):
    id: int

class ShipmentBase(BaseModel):
    carrier_id: int
    order_reference: str
    total_weight: int = Field(..., gt=0)
    dispatch_date: datetime.date
    shift: ShiftEnum

class ShipmentCreate(ShipmentBase):
    pass

class Shipment(ShipmentBase):
    id: int

carriers_db = [
    {"id": 1, "code": "GHN", "name": "Giao Hang Nhanh", "max_weight_capacity": 5000, "status": "ACTIVE"},
    {"id": 2, "code": "GHTK", "name": "Giao Hang Tiet Kiem", "max_weight_capacity": 3000, "status": "ACTIVE"},
    {"id": 3, "code": "VTP", "name": "Viettel Post", "max_weight_capacity": 10000, "status": "SUSPENDED"}
]

shipments_db = [
    {
        "id": 1,
        "carrier_id": 1,
        "order_reference": "ORD-2026-001",
        "total_weight": 4200,
        "dispatch_date": datetime.date(2026, 7, 1),
        "shift": "MORNING"
    }
]

def get_carrier_by_id(carrier_id: int):
    for c in carriers_db:
        if c["id"] == carrier_id:
            return c
    return None


@app.post("/carriers", response_model=Carrier, status_code=201)
def create_carrier(carrier: CarrierCreate):
    if any(c["code"] == carrier.code for c in carriers_db):
        raise HTTPException(status_code=400, detail="Mã code đối tác đã tồn tại.")
    
    new_id = max([c["id"] for c in carriers_db], default=0) + 1
    new_carrier = carrier.dict()
    new_carrier["id"] = new_id
    carriers_db.append(new_carrier)
    return new_carrier

@app.get("/carriers", response_model=List[Carrier])
def get_carriers(
    keyword: Optional[str] = None,
    status: Optional[CarrierStatus] = None,
    min_weight: Optional[int] = Query(None)
):
    results = carriers_db

    if keyword:
        keyword = keyword.lower()
        results = [c for c in results if keyword in c["code"].lower() or keyword in c["name"].lower()]
    
    if status:
        results = [c for c in results if c["status"] == status.value]
    
    if min_weight is not None:
        results = [c for c in results if c["max_weight_capacity"] >= min_weight]

    return results

@app.get("/carriers/{carrier_id}", response_model=Carrier)
def get_carrier(carrier_id: int):
    carrier = get_carrier_by_id(carrier_id)
    if not carrier:
        raise HTTPException(status_code=404, detail="Carrier not found")
    return carrier

@app.put("/carriers/{carrier_id}", response_model=Carrier)
def update_carrier(carrier_id: int, carrier_update: CarrierUpdate):
    carrier = get_carrier_by_id(carrier_id)
    if not carrier:
        raise HTTPException(status_code=404, detail="Carrier not found")
    
    if carrier_update.code and carrier_update.code != carrier["code"]:
        if any(c["code"] == carrier_update.code for c in carriers_db):
            raise HTTPException(status_code=400, detail="Mã code đối tác đã tồn tại.")

    update_data = carrier_update.dict(exclude_unset=True)
    for key, value in update_data.items():
        if isinstance(value, Enum):
            carrier[key] = value.value
        else:
            carrier[key] = value
            
    return carrier

@app.delete("/carriers/{carrier_id}", status_code=204)
def delete_carrier(carrier_id: int):
    carrier = get_carrier_by_id(carrier_id)
    if not carrier:
        raise HTTPException(status_code=404, detail="Carrier not found")
    carriers_db.remove(carrier)
    return None


@app.post("/shipments", response_model=Shipment, status_code=201)
def create_shipment(shipment: ShipmentCreate):
    carrier = get_carrier_by_id(shipment.carrier_id)
    
    if not carrier:
        raise HTTPException(status_code=404, detail="Carrier not found")
    
    if carrier["status"] != CarrierStatus.ACTIVE.value:
        raise HTTPException(status_code=400, detail="Đối tác vận chuyển không ở trạng thái ACTIVE.")
    
    if shipment.total_weight > carrier["max_weight_capacity"]:
        raise HTTPException(status_code=400, detail="Khối lượng chuyến hàng vượt quá năng lực vận chuyển của đối tác.")
    
    for s in shipments_db:
        if (s["carrier_id"] == shipment.carrier_id and 
            s["dispatch_date"] == shipment.dispatch_date and 
            s["shift"] == shipment.shift.value):
            raise HTTPException(status_code=400, detail="Đối tác đã được xếp lịch trong ca làm việc và ngày này.")
            
    new_id = max([s["id"] for s in shipments_db], default=0) + 1
    new_shipment = shipment.dict()
    new_shipment["id"] = new_id
    new_shipment["shift"] = new_shipment["shift"].value 
    
    shipments_db.append(new_shipment)
    return new_shipment

@app.get("/shipments", response_model=List[Shipment])
def get_shipments():
    return shipments_db