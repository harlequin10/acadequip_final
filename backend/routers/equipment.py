# routers/equipment.py - COMPLETE MODIFIED VERSION WITH BROKEN/MAINTENANCE SUPPORT
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from db import db
from models import EquipmentCreate, EquipmentOut, EquipmentUpdate
from auth import get_current_user
from utils import oid_str, to_oid
from datetime import datetime
import os
from typing import Optional, List
import shutil
import uuid

router = APIRouter(prefix="/equipment", tags=["equipment"])

# Create uploads directory if it doesn't exist
UPLOAD_DIR = "uploads/equipment"
os.makedirs(UPLOAD_DIR, exist_ok=True)

def doc_to_equipment_out(doc):
    # Calculate available_count if not stored
    total = doc.get("total_count", 0)
    broken = doc.get("broken_count", 0)
    maintenance = doc.get("maintenance_count", 0)
    available = doc.get("available_count", 0)
    
    # If available_count is not stored, calculate it
    if available == 0 and total > 0:
        available = total - broken - maintenance
    
    return EquipmentOut(
        id=str(doc["_id"]),
        name=doc["name"],
        description=doc.get("description",""),
        category=doc.get("category",""),
        total_count=total,
        available_count=available,
        broken_count=broken,
        maintenance_count=maintenance,
        price_php=(doc.get("price_cents",0)/100.0),
        status=doc.get("status",""),
        image_urls=doc.get("image_urls", [])
    )

async def save_uploaded_files(files: List[UploadFile]) -> List[str]:
    """Save multiple uploaded files and return their URLs"""
    saved_urls = []
    
    for file in files:
        if file and file.filename:
            # Generate unique filename
            file_ext = os.path.splitext(file.filename)[1]
            unique_filename = f"{uuid.uuid4().hex}{file_ext}"
            file_path = os.path.join(UPLOAD_DIR, unique_filename)
            
            # Save the file
            with open(file_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)
            
            # Create URL
            image_url = f"/uploads/equipment/{unique_filename}"
            saved_urls.append(image_url)
    
    return saved_urls

async def delete_image_files(image_urls: List[str]):
    """Delete image files from disk"""
    for image_url in image_urls:
        if image_url and image_url.startswith("/uploads/equipment/"):
            file_path = image_url.replace("/uploads/equipment/", UPLOAD_DIR + "/")
            if os.path.exists(file_path):
                os.remove(file_path)

# Manager: create equipment with multiple image uploads
@router.post("/", response_model=EquipmentOut)
async def create_equipment(
    name: str = Form(...),
    description: str = Form(""),
    category: str = Form(""),
    total_count: int = Form(...),
    broken_count: int = Form(0),
    maintenance_count: int = Form(0),
    price_php: float = Form(...),
    status: str = Form("good"),
    images: List[UploadFile] = File([]),
    current=Depends(get_current_user)
):
    if current["role"] != "manager":
        raise HTTPException(status_code=403, detail="Only manager can create equipment")
    
    # Validate counts
    if broken_count < 0 or maintenance_count < 0:
        raise HTTPException(status_code=400, detail="Counts cannot be negative")
    
    if broken_count + maintenance_count > total_count:
        raise HTTPException(status_code=400, detail="Broken + Maintenance cannot exceed total count")
    
    # Calculate available count
    available_count = total_count - broken_count - maintenance_count
    
    # Save multiple images
    image_urls = await save_uploaded_files(images)
    
    price_cents = int(round(price_php * 100))
    doc = {
        "name": name,
        "description": description,
        "category": category,
        "total_count": total_count,
        "available_count": available_count,
        "broken_count": broken_count,
        "maintenance_count": maintenance_count,
        "price_cents": price_cents,
        "status": status,
        "image_urls": image_urls,
        "created_at": datetime.utcnow()
    }
    res = await db.equipment.insert_one(doc)
    doc["_id"] = res.inserted_id
    return doc_to_equipment_out(doc)

# List equipment (all roles)
@router.get("/", response_model=list[EquipmentOut])
async def list_equipment():
    cursor = db.equipment.find({})
    out = []
    async for doc in cursor:
        out.append(doc_to_equipment_out(doc))
    return out

# Manager: update equipment details with multiple images
@router.put("/{equipment_id}", response_model=EquipmentOut)
async def update_equipment(
    equipment_id: str,
    name: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    category: Optional[str] = Form(None),
    total_count: Optional[int] = Form(None),
    broken_count: Optional[int] = Form(None),
    maintenance_count: Optional[int] = Form(None),
    price_php: Optional[float] = Form(None),
    status: Optional[str] = Form(None),
    images: List[UploadFile] = File([]),
    keep_existing: Optional[bool] = Form(True),
    current=Depends(get_current_user)
):
    if current["role"] != "manager":
        raise HTTPException(status_code=403, detail="Only manager can update equipment")
    
    doc = await db.equipment.find_one({"_id": to_oid(equipment_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Equipment not found")
    
    update_data = {}
    
    # Handle text fields
    if name is not None: update_data["name"] = name
    if description is not None: update_data["description"] = description
    if category is not None: update_data["category"] = category
    
    # Handle counts
    if total_count is not None:
        update_data["total_count"] = total_count
    
    if broken_count is not None:
        update_data["broken_count"] = broken_count
    
    if maintenance_count is not None:
        update_data["maintenance_count"] = maintenance_count
    
    # Calculate available count
    new_total = update_data.get("total_count", doc.get("total_count", 0))
    new_broken = update_data.get("broken_count", doc.get("broken_count", 0))
    new_maintenance = update_data.get("maintenance_count", doc.get("maintenance_count", 0))
    
    # Validate counts
    if new_broken + new_maintenance > new_total:
        raise HTTPException(status_code=400, detail="Broken + Maintenance cannot exceed total count")
    
    update_data["available_count"] = new_total - new_broken - new_maintenance
    
    if price_php is not None:
        update_data["price_cents"] = int(round(price_php * 100))
    
    if status is not None:
        update_data["status"] = status
    
    # Handle image uploads
    existing_images = doc.get("image_urls", [])
    
    if not keep_existing:
        # Delete all existing images
        await delete_image_files(existing_images)
        existing_images = []
    
    if images:
        # Save new images
        new_image_urls = await save_uploaded_files(images)
        # Combine with existing if keep_existing is True
        if keep_existing:
            all_images = existing_images + new_image_urls
        else:
            all_images = new_image_urls
        update_data["image_urls"] = all_images
    elif not keep_existing:
        # If no new images and not keeping existing, set empty list
        update_data["image_urls"] = []
    
    await db.equipment.update_one({"_id": to_oid(equipment_id)}, {"$set": update_data})
    doc = await db.equipment.find_one({"_id": to_oid(equipment_id)})
    return doc_to_equipment_out(doc)

# Get single equipment
@router.get("/{equipment_id}", response_model=EquipmentOut)
async def get_equipment(equipment_id: str):
    doc = await db.equipment.find_one({"_id": to_oid(equipment_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Equipment not found")
    return doc_to_equipment_out(doc)

# Staff: update inventory - ENHANCED VERSION
@router.patch("/{equipment_id}/inventory", response_model=EquipmentOut)
async def staff_update_inventory(equipment_id: str, payload: dict, current=Depends(get_current_user)):
    if current["role"] not in ["manager", "staff"]:
        raise HTTPException(status_code=403, detail="Only staff or manager can update inventory")
    
    doc = await db.equipment.find_one({"_id": to_oid(equipment_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Equipment not found")
    
    update = {}
    
    # Handle all possible updates
    if "total_count" in payload:
        update["total_count"] = int(payload["total_count"])
    
    if "broken_count" in payload:
        update["broken_count"] = int(payload["broken_count"])
    
    if "maintenance_count" in payload:
        update["maintenance_count"] = int(payload["maintenance_count"])
    
    if "available_count" in payload:
        update["available_count"] = int(payload["available_count"])
    elif "total_count" in payload or "broken_count" in payload or "maintenance_count" in payload:
        # Calculate new available count
        new_total = update.get("total_count", doc.get("total_count", 0))
        new_broken = update.get("broken_count", doc.get("broken_count", 0))
        new_maintenance = update.get("maintenance_count", doc.get("maintenance_count", 0))
        update["available_count"] = new_total - new_broken - new_maintenance
    
    if "status" in payload:
        update["status"] = payload["status"]
    
    # Validate counts
    total = update.get("total_count", doc.get("total_count", 0))
    broken = update.get("broken_count", doc.get("broken_count", 0))
    maintenance = update.get("maintenance_count", doc.get("maintenance_count", 0))
    available = update.get("available_count", doc.get("available_count", 0))
    
    if broken + maintenance > total:
        raise HTTPException(status_code=400, detail="Broken + Maintenance cannot exceed total count")
    
    if available != total - broken - maintenance:
        raise HTTPException(status_code=400, detail="Available count must equal total - broken - maintenance")
    
    if update:
        await db.equipment.update_one({"_id": to_oid(equipment_id)}, {"$set": update})
    
    doc = await db.equipment.find_one({"_id": to_oid(equipment_id)})
    return doc_to_equipment_out(doc)

# Delete equipment
@router.delete("/{equipment_id}")
async def delete_equipment(equipment_id: str, current=Depends(get_current_user)):
    if current["role"] != "manager":
        raise HTTPException(status_code=403, detail="Only manager can delete equipment")
    
    doc = await db.equipment.find_one({"_id": to_oid(equipment_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Equipment not found")
    
    # Delete all image files
    image_urls = doc.get("image_urls", [])
    await delete_image_files(image_urls)
    
    # Delete from database
    result = await db.equipment.delete_one({"_id": to_oid(equipment_id)})
    
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Equipment not found")
    
    return {"message": "Equipment deleted successfully"}

# Manage images separately
@router.post("/{equipment_id}/images")
async def add_equipment_images(
    equipment_id: str,
    images: List[UploadFile] = File(...),
    current=Depends(get_current_user)
):
    if current["role"] != "manager":
        raise HTTPException(status_code=403, detail="Only manager can add images")
    
    doc = await db.equipment.find_one({"_id": to_oid(equipment_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Equipment not found")
    
    # Save new images
    new_image_urls = await save_uploaded_files(images)
    
    # Add to existing images
    existing_images = doc.get("image_urls", [])
    all_images = existing_images + new_image_urls
    
    await db.equipment.update_one(
        {"_id": to_oid(equipment_id)},
        {"$set": {"image_urls": all_images}}
    )
    
    return {"message": f"Added {len(new_image_urls)} images", "image_urls": all_images}

@router.delete("/{equipment_id}/images/{image_index}")
async def delete_equipment_image(
    equipment_id: str,
    image_index: int,
    current=Depends(get_current_user)
):
    if current["role"] != "manager":
        raise HTTPException(status_code=403, detail="Only manager can delete images")
    
    doc = await db.equipment.find_one({"_id": to_oid(equipment_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Equipment not found")
    
    image_urls = doc.get("image_urls", [])
    
    if image_index < 0 or image_index >= len(image_urls):
        raise HTTPException(status_code=400, detail="Invalid image index")
    
    # Delete the specific image file
    image_to_delete = image_urls[image_index]
    if image_to_delete and image_to_delete.startswith("/uploads/equipment/"):
        file_path = image_to_delete.replace("/uploads/equipment/", UPLOAD_DIR + "/")
        if os.path.exists(file_path):
            os.remove(file_path)
    
    # Remove from list
    image_urls.pop(image_index)
    
    await db.equipment.update_one(
        {"_id": to_oid(equipment_id)},
        {"$set": {"image_urls": image_urls}}
    )
    
    return {"message": "Image deleted", "image_urls": image_urls}