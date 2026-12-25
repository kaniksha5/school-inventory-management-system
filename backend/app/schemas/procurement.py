from datetime import date
from pydantic import BaseModel, Field

class LineInput(BaseModel):
    item_id: int
    quantity: int = Field(gt=0)

class OrderInput(BaseModel):
    school_id: int
    supplier_id: int
    expected: date
    lines: list[LineInput] = Field(min_length=1)

class Receive(BaseModel):
    line_id: int
    quantity: int = Field(gt=0)
    notes: str | None = None
