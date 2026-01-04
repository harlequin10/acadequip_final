# routers/users.py - COMPLETE FILE
from fastapi import APIRouter, Depends, HTTPException, status
from db import db
from models import UserCreate, UserOut
from models import UserUpdate
from auth import hash_password, verify_password, create_access_token, get_current_user
from utils import oid_str, to_oid
from datetime import datetime
from bson import ObjectId  # ADD THIS IMPORT
from fastapi.security import OAuth2PasswordRequestForm

router = APIRouter(prefix="/users", tags=["users"])

# helper
def user_out_from_db(doc):
    return UserOut(
        id=str(doc["_id"]),
        email=doc["email"],
        first_name=doc.get("first_name",""),
        middle_name=doc.get("middle_name",""),
        last_name=doc.get("last_name",""),
        student_id=doc.get("student_id"),
        role=doc["role"],
        is_active=doc.get("is_active", True),
        created_at=doc.get("created_at")
    )

@router.post("/register", response_model=UserOut)
async def register(user: UserCreate):
    # Students register only; managers add staff through manager endpoints.
    if user.role != "student":
        raise HTTPException(status_code=403, detail="Only students may self-register")
    exists = await db.users.find_one({"email": user.email})
    if exists:
        raise HTTPException(status_code=400, detail="Email already registered")
    # Ensure student_id uniqueness
    if user.student_id:
        sid_exists = await db.users.find_one({"student_id": user.student_id})
        if sid_exists:
            raise HTTPException(status_code=400, detail="student_id already registered")
    hashed = hash_password(user.password)
    doc = {
        "email": user.email,
        "first_name": user.first_name,
        "student_id": user.student_id,
        "middle_name": user.middle_name,
        "last_name": user.last_name,
        "hashed_password": hashed,
        "role": "student",
        "is_active": True,
        "created_at": datetime.utcnow(),
        "created_by": None
    }
    res = await db.users.insert_one(doc)
    doc["_id"] = res.inserted_id
    return user_out_from_db(doc)

@router.post("/token")
async def login_token(form: OAuth2PasswordRequestForm = Depends()):
    # form.username = email, form.password = password
    user = await db.users.find_one({"email": form.username})
    if not user:
        raise HTTPException(status_code=400, detail="Incorrect email or password")
    if not verify_password(form.password, user["hashed_password"]):
        raise HTTPException(status_code=400, detail="Incorrect email or password")
    token = create_access_token({"id": str(user["_id"]), "email": user["email"], "role": user["role"]})
    return {"access_token": token, "token_type": "bearer"}

# Manager-only: create staff or manager user
@router.post("/create_user", response_model=UserOut)
async def create_user(user: UserCreate, current=Depends(get_current_user)):
    if current["role"] != "manager":
        raise HTTPException(status_code=403, detail="Only manager can create users")
    # allow creating staff or manager
    if user.role not in ["staff", "manager", "student"]:
        raise HTTPException(status_code=400, detail="Invalid role")
    # students created by manager must still have student email domain if role student
    exists = await db.users.find_one({"email": user.email})
    if exists:
        raise HTTPException(status_code=400, detail="Email already registered")
    # Ensure student_id uniqueness when provided
    if user.student_id:
        sid_exists = await db.users.find_one({"student_id": user.student_id})
        if sid_exists:
            raise HTTPException(status_code=400, detail="student_id already registered")
    hashed = hash_password(user.password)
    doc = {
        "email": user.email,
        "first_name": user.first_name,
        "student_id": user.student_id,
        "middle_name": user.middle_name,
        "last_name": user.last_name,
        "hashed_password": hashed,
        "role": user.role,
        "is_active": True,
        "created_at": datetime.utcnow(),
        "created_by": to_oid(current["id"])
    }
    res = await db.users.insert_one(doc)
    doc["_id"] = res.inserted_id
    return user_out_from_db(doc)

# Basic endpoint to list users (manager only)
@router.get("/", response_model=list[UserOut])
async def list_users(current=Depends(get_current_user)):
    if current["role"] != "manager":
        raise HTTPException(status_code=403, detail="Only manager can list users")
    cursor = db.users.find({})
    out = []
    async for doc in cursor:
        out.append(user_out_from_db(doc))
    return out

# Get current user info
@router.get("/me", response_model=UserOut)
async def get_current_user_info(current=Depends(get_current_user)):
    user = await db.users.find_one({"_id": to_oid(current["id"])})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user_out_from_db(user)

@router.patch("/me", response_model=UserOut)
async def update_current_user(updates: UserUpdate, current=Depends(get_current_user)):
    user = await db.users.find_one({"_id": to_oid(current["id"])})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    update_doc = {}
    # Only allow editing name fields and student_id
    if updates.first_name is not None:
        update_doc["first_name"] = updates.first_name
    if updates.middle_name is not None:
        update_doc["middle_name"] = updates.middle_name
    if updates.last_name is not None:
        update_doc["last_name"] = updates.last_name
    if updates.student_id is not None:
        # validate uniqueness
        exists = await db.users.find_one({"student_id": updates.student_id})
        if exists and str(exists.get("_id")) != current["id"]:
            raise HTTPException(status_code=400, detail="student_id already registered")
        update_doc["student_id"] = updates.student_id

    if not update_doc:
        return user_out_from_db(user)

    await db.users.update_one({"_id": to_oid(current["id"])}, {"$set": update_doc})
    user = await db.users.find_one({"_id": to_oid(current["id"])})
    return user_out_from_db(user)

# ========== ADD THESE MISSING ENDPOINTS ==========

# GET user by ID (manager only)
@router.get("/{user_id}", response_model=UserOut)
async def get_user_by_id(user_id: str, current=Depends(get_current_user)):
    if current["role"] != "manager":
        raise HTTPException(status_code=403, detail="Only manager can view user details")
    
    if not ObjectId.is_valid(user_id):
        raise HTTPException(status_code=400, detail="Invalid user ID format")
    
    user = await db.users.find_one({"_id": ObjectId(user_id)})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    return user_out_from_db(user)

# PATCH/UPDATE user by ID (for manager to approve/edit)
@router.patch("/{user_id}", response_model=UserOut)
async def update_user_by_id(
    user_id: str, 
    updates: dict,
    current=Depends(get_current_user)
):
    # Only managers can update other users
    if current["role"] != "manager":
        raise HTTPException(status_code=403, detail="Only manager can update users")
    
    if not ObjectId.is_valid(user_id):
        raise HTTPException(status_code=400, detail="Invalid user ID format")
    
    user = await db.users.find_one({"_id": ObjectId(user_id)})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Fields that can be updated by manager
    allowed_fields = ["is_active", "first_name", "middle_name", "last_name", "student_id"]
    update_doc = {}
    
    for field, value in updates.items():
        if field in allowed_fields:
            update_doc[field] = value
    
    # Validate student_id uniqueness if being updated
    if "student_id" in update_doc and update_doc["student_id"]:
        exists = await db.users.find_one({
            "student_id": update_doc["student_id"],
            "_id": {"$ne": ObjectId(user_id)}
        })
        if exists:
            raise HTTPException(status_code=400, detail="student_id already registered")
    
    if not update_doc:
        raise HTTPException(status_code=400, detail="No valid fields to update")
    
    await db.users.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": update_doc}
    )
    
    # Return updated user
    updated_user = await db.users.find_one({"_id": ObjectId(user_id)})
    return user_out_from_db(updated_user)

# DELETE user by ID
@router.delete("/{user_id}")
async def delete_user_by_id(user_id: str, current=Depends(get_current_user)):
    # Only managers can delete users
    if current["role"] != "manager":
        raise HTTPException(status_code=403, detail="Only manager can delete users")
    
    if not ObjectId.is_valid(user_id):
        raise HTTPException(status_code=400, detail="Invalid user ID format")
    
    # Prevent self-deletion
    if user_id == current["id"]:
        raise HTTPException(status_code=400, detail="Cannot delete your own account")
    
    user = await db.users.find_one({"_id": ObjectId(user_id)})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    result = await db.users.delete_one({"_id": ObjectId(user_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    
    return {"message": "User deleted successfully"}