from pydantic import BaseModel, Field

class RequestLineInput(BaseModel):
    item_id: int
    quantity: int = Field(gt=0)

class RequestInput(BaseModel):
    items: list[RequestLineInput] = Field(min_length=1)
    reason: str = Field(min_length=1)

class RequestQuantityInput(BaseModel):
    quantity: int = Field(gt=0)

class Decision(BaseModel):
    action: str
    comment: str = ""
