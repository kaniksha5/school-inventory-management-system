from decimal import Decimal
from pydantic import BaseModel, Field

class ItemSupplierInput(BaseModel):
    supplier_id: int = Field(gt=0)
    unit_price: Decimal = Field(ge=0, max_digits=10, decimal_places=2)

class ItemInput(BaseModel):
    name: str = Field(min_length=1,max_length=150)
    school_id: int
    category_id: int
    unit: str = Field(min_length=1, max_length=30)
    lead_days: int = Field(default=14, ge=1)
    safety: int = Field(default=5, ge=0)
    reorder: int = Field(default=10, ge=0)
    minimum: int = Field(default=1, ge=1)
    suppliers: list["ItemSupplierInput"] | None = None

class MasterInput(BaseModel):
    name: str = Field(min_length=1,max_length=160)
    school_id: int | None = None

class Movement(BaseModel):
    item_id: int
    department_id: int | None = None
    quantity: int = Field(gt=0)
    kind: str
    notes: str | None = None
