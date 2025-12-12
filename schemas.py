from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

# Схемы для Operator
class OperatorBase(BaseModel):
    name: str = Field(..., example="Иван Петров")
    max_leads: int = Field(10, ge=0, example=10)
    is_active: bool = Field(True, example=True)

class OperatorCreate(OperatorBase):
    pass

class OperatorUpdate(BaseModel):
    name: Optional[str] = Field(None, example="Иван Сидоров")
    max_leads: Optional[int] = Field(None, ge=0, example=15)
    is_active: Optional[bool] = Field(None, example=False)

class Operator(OperatorBase):
    id: int
    current_leads_count: int = Field(0, ge=0, example=3)

    class Config:
        # Изменено: orm_mode на from_attributes
        from_attributes = True

# Схемы для Source
class SourceBase(BaseModel):
    name: str = Field(..., example="Telegram_Bot_A")

class SourceCreate(SourceBase):
    pass

class Source(SourceBase):
    id: int

    class Config:
        # Изменено: orm_mode на from_attributes
        from_attributes = True

# Схемы для SourceOperatorConfig
class SourceOperatorConfigBase(BaseModel):
    operator_id: int = Field(..., example=1)
    weight: int = Field(1, ge=0, example=10)

class SourceOperatorConfigCreate(SourceOperatorConfigBase):
    pass

class SourceOperatorConfig(SourceOperatorConfigBase):
    id: int
    source_id: int

    class Config:
        # Изменено: orm_mode на from_attributes
        from_attributes = True

#Схемы для Call
class CallCreate(BaseModel):
    external_lead_id: str = Field(..., example="user_12345")
    source_name: str = Field(..., example="Telegram_Bot_A")
    additional_data: Optional[str] = Field(None, example='{"message": "Привет, мне нужна помощь!"}')

class Call(BaseModel):
    id: int
    lead_id: int
    source_id: int
    operator_id: Optional[int] = Field(None, example=1)
    is_active: bool
    created_at: datetime
    additional_data: Optional[str] = None

    class Config:
        # Изменено: orm_mode на from_attributes
        from_attributes = True

# Схемы для Lead
class LeadBase(BaseModel):
    external_id: str = Field(..., example="user_12345")
    name: Optional[str] = Field(None, example="Клиент 123")

class LeadCreate(LeadBase):
    pass

class Lead(LeadBase):
    id: int
    calls: List[Call] = []

    class Config:
        # Изменено: orm_mode на from_attributes
        from_attributes = True

# Схемы для отчетов
class OperatorLoadReport(BaseModel):
    name: str
    current_leads: int
    max_leads: int

class CallsBySourceReport(BaseModel):
    source_name: str
    total_calls: int

class DistributionReport(BaseModel):
    operators_load: List[OperatorLoadReport]
    calls_by_source: List[CallsBySourceReport]