
from pydantic import BaseModel, EmailStr, Field, field_validator, ValidationError
from typing import Optional, List
from datetime import datetime


# --- Users ---
class UserCreate(BaseModel):
    email: EmailStr
    first_name: str
    middle_name: Optional[str] = ""
    student_id: Optional[str] = None
    last_name: str
    password: str
    role: Optional[str] = "student"  # default student

    @field_validator("email")
    @classmethod
    def check_student_domain(cls, v: EmailStr, info):
        role = info.data.get("role", "student")
        if role == "student" and not str(v).endswith("@msugensan.edu.ph"):
            raise ValueError("Student email must be @msugensan.edu.ph")
        return v

    @field_validator("student_id")
    @classmethod
    def check_student_id_format(cls, v: Optional[str], info):
        import re
        role = info.data.get("role", "student")
        if role == "student":
            if not v:
                raise ValueError("student_id is required for students")
            if not re.match(r"^\d{4}-\d{4}$", v):
                raise ValueError("student_id must be in format 0000-0000")
        # for non-students, it's optional
        return v

class UserOut(BaseModel):
    id: str
    email: EmailStr
    first_name: str
    middle_name: Optional[str]
    student_id: Optional[str]
    last_name: str
    role: str
    is_active: bool
    created_at: datetime

# Validation model for updates to user profile
class UserUpdate(BaseModel):
    first_name: Optional[str]
    middle_name: Optional[str]
    last_name: Optional[str]
    student_id: Optional[str]

    @field_validator("student_id")
    @classmethod
    def validate_student_id(cls, v: Optional[str]):
        if v is None:
            return v
        import re
        if not re.match(r"^\d{4}-\d{4}$", v):
            raise ValueError("student_id must be in format 0000-0000")
        return v

# --- Equipment ---
class EquipmentCreate(BaseModel):
    name: str
    description: Optional[str] = ""
    category: Optional[str] = ""
    total_count: int = Field(..., ge=0)
    price_php: float = Field(..., ge=0)
    status: str = "good"
    # NEW FIELDS: Track broken and maintenance counts separately
    broken_count: int = Field(0, ge=0)
    maintenance_count: int = Field(0, ge=0)
    image_urls: List[str] = []
    
    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str):
        allowed_statuses = ["good", "warning", "maintenance", "broken"]
        if v not in allowed_statuses:
            raise ValueError(f"Status must be one of: {', '.join(allowed_statuses)}")
        return v
    
    @field_validator("broken_count", "maintenance_count")
    @classmethod
    def validate_counts(cls, v: int, info):
        if "total_count" in info.data:
            if v > info.data["total_count"]:
                raise ValueError(f"Cannot exceed total count")
        return v

class EquipmentUpdate(BaseModel):
    name: Optional[str]
    description: Optional[str]
    category: Optional[str]
    total_count: Optional[int] = Field(None, ge=0)
    price_php: Optional[float] = Field(None, ge=0)
    status: Optional[str]
    # NEW: Allow updating these counts
    broken_count: Optional[int] = Field(None, ge=0)
    maintenance_count: Optional[int] = Field(None, ge=0)
    image_urls: Optional[List[str]]
    
    @field_validator("status")
    @classmethod
    def validate_status(cls, v: Optional[str]):
        if v is not None:
            allowed_statuses = ["good", "warning", "maintenance", "broken"]
            if v not in allowed_statuses:
                raise ValueError(f"Status must be one of: {', '.join(allowed_statuses)}")
        return v

class EquipmentOut(BaseModel):
    id: str
    name: str
    description: Optional[str]
    category: Optional[str]
    total_count: int
    available_count: int
    # NEW: Include these fields in output
    broken_count: int
    maintenance_count: int
    price_php: float
    status: str
    image_urls: List[str] = []
    
    @field_validator("available_count", mode="before")
    @classmethod
    def calculate_available_count(cls, v, info):
        # Calculate available count if not provided
        if v is None and isinstance(info.data, dict):
            total = info.data.get("total_count", 0)
            broken = info.data.get("broken_count", 0)
            maintenance = info.data.get("maintenance_count", 0)
            return total - broken - maintenance
        return v

# --- Cart ---
class CartItem(BaseModel):
    equipment_id: str
    quantity: int = Field(..., ge=1)

class CartCreate(BaseModel):
    items: List[CartItem]

# --- Rental flow ---
class RentalCreate(BaseModel):
    start_date: datetime
    duration_days: int = Field(..., ge=1)

class RentalReturn(BaseModel):
    rating: int | None = Field(None, ge=1, le=5)
    review: str | None = None

