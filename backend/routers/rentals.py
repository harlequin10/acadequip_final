# routers/rentals.py - UPDATED VERSION WITH AUTO-CANCEL
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from auth import get_current_user
from db import db
from utils import to_oid, add_days, now_utc
from models import RentalCreate, RentalReturn
from datetime import datetime, timedelta
from typing import List, Optional
from pydantic import BaseModel
import asyncio

router = APIRouter(prefix="/rentals", tags=["rentals"])

class CancelRental(BaseModel):
    reason: Optional[str] = None

class UpdateRentalStatus(BaseModel):
    status: str
    cancelled_reason: Optional[str] = None

# Background task for auto-cancellation
async def check_and_cancel_expired_rentals():
    """Check for and cancel expired rentals"""
    try:
        # Find rentals that are pending and started more than 2 hours ago
        two_hours_ago = now_utc() - timedelta(hours=2)
        
        expired_rentals = []
        cursor = db.rentals.find({
            "status": "pending",
            "start_date": {"$lt": two_hours_ago}
        })
        
        async for rental in cursor:
            # Return available_count back to equipment
            for item in rental.get("items", []):
                await db.equipment.update_one(
                    {"_id": item["equipment_id"]}, 
                    {"$inc": {"available_count": item.get("quantity", 0)}}
                )
            
            # Update rental status
            await db.rentals.update_one(
                {"_id": rental["_id"]},
                {"$set": {
                    "status": "cancelled",
                    "cancelled_at": now_utc(),
                    "cancelled_reason": "Auto-cancelled: Not picked up within 2 hours",
                    "last_updated": now_utc()
                }}
            )
            
            expired_rentals.append(str(rental["_id"]))
        
        if expired_rentals:
            print(f"[AUTO-CANCEL] Cancelled {len(expired_rentals)} expired rentals: {expired_rentals}")
        return len(expired_rentals)
        
    except Exception as e:
        print(f"[AUTO-CANCEL ERROR] {e}")
        return 0

# Run auto-cancel check when creating new rental
async def check_expired_on_rental_creation():
    """Check for expired rentals when creating a new rental"""
    await check_and_cancel_expired_rentals()

# Create rental from cart (student) - UPDATED
@router.post("/create")
async def create_rental(payload: RentalCreate, background_tasks: BackgroundTasks, current=Depends(get_current_user)):
    if current["role"] != "student":
        raise HTTPException(status_code=403, detail="Only students can create rentals")
    
    # First check for any expired rentals
    background_tasks.add_task(check_expired_on_rental_creation)
    
    cart = await db.carts.find_one({"student_id": to_oid(current["id"])})
    if not cart or not cart.get("items"):
        raise HTTPException(status_code=400, detail="Cart is empty")
    
    # Check availability and compute price
    items = []
    total_cents = 0
    for it in cart["items"]:
        eq = await db.equipment.find_one({"_id": it["equipment_id"]})
        if not eq:
            raise HTTPException(status_code=404, detail=f"Equipment {it['equipment_id']} not found")
        if it["quantity"] > eq.get("available_count", 0):
            raise HTTPException(status_code=400, detail=f"Not enough {eq['name']} available")
        
        price_cents = eq.get("price_cents", 0)
        items.append({
            "equipment_id": it["equipment_id"],
            "quantity": it["quantity"],
            "price_cents_at_rental": price_cents,
            "equipment_name": eq.get("name", "Unknown Equipment")
        })
        total_cents += price_cents * it["quantity"] * payload.duration_days
    
    # Reduce equipment available_count (reserve them)
    for it in items:
        await db.equipment.update_one(
            {"_id": it["equipment_id"]}, 
            {"$inc": {"available_count": -it["quantity"]}}
        )
    
    # Calculate due date
    start_date = payload.start_date
    due_date = add_days(start_date, payload.duration_days)
    
    rental_doc = {
        "student_id": to_oid(current["id"]),
        "student_name": f"{current.get('first_name', '')} {current.get('last_name', '')}".strip(),
        "student_email": current.get("email", ""),
        "items": items,
        "start_date": start_date,
        "duration_days": payload.duration_days,
        "due_date": due_date,
        "returned": False,
        "returned_at": None,
        "total_price_cents": total_cents,
        "status": "pending",  # Start as pending
        "rating": None,
        "review": None,
        "created_at": now_utc(),
        "last_updated": now_utc(),
        "picked_up_at": None,  # When student actually picks up
        "cancelled_at": None,
        "cancelled_reason": None
    }
    
    res = await db.rentals.insert_one(rental_doc)
    
    # Clear cart
    await db.carts.delete_one({"student_id": to_oid(current["id"])})
    
    return {
        "rental_id": str(res.inserted_id),
        "total_php": total_cents/100.0,
        "due_date": rental_doc["due_date"],
        "status": "pending",
        "message": "Rental request submitted. Please pick up equipment within 2 hours of start time."
    }

# Student returns rental - UPDATED
@router.post("/{rental_id}/return")
async def return_rental(rental_id: str, payload: RentalReturn, current=Depends(get_current_user)):
    rental = await db.rentals.find_one({"_id": to_oid(rental_id)})
    if not rental:
        raise HTTPException(status_code=404, detail="Rental not found")
    
    # Only student who owns it or manager/staff can return
    if str(rental["student_id"]) != current["id"] and current["role"] not in ["manager", "staff"]:
        raise HTTPException(status_code=403, detail="Not allowed to return this rental")
    
    if rental.get("returned"):
        raise HTTPException(status_code=400, detail="Already returned")
    
    # Only can return if status is "rented" or "active"
    if rental.get("status") not in ["rented", "active", "ongoing"]:
        raise HTTPException(status_code=400, detail="Cannot return a rental that hasn't been picked up yet")
    
    # Increment available_count back
    for it in rental["items"]:
        await db.equipment.update_one(
            {"_id": it["equipment_id"]}, 
            {"$inc": {"available_count": it["quantity"]}}
        )
    
    updates = {
        "returned": True,
        "returned_at": now_utc(),
        "status": "completed",
        "last_updated": now_utc()
    }
    
    if payload.rating is not None:
        updates["rating"] = payload.rating
    if payload.review is not None:
        updates["review"] = payload.review
    
    await db.rentals.update_one({"_id": to_oid(rental_id)}, {"$set": updates})
    
    return {"message": "Equipment returned successfully", "status": "completed"}

# List rentals - UPDATED
@router.get("/")
async def list_rentals(current=Depends(get_current_user)):
    # Manager sees all, staff sees all, student sees only theirs
    if current["role"] == "manager" or current["role"] == "staff":
        cursor = db.rentals.find({})
    else:
        cursor = db.rentals.find({"student_id": to_oid(current["id"])})
    
    out = []
    async for doc in cursor:
        out.append({
            "id": str(doc["_id"]),
            "rental_id": str(doc["_id"]),  # For compatibility
            "student_id": str(doc["student_id"]),
            "student_name": doc.get("student_name", ""),
            "student_email": doc.get("student_email", ""),
            "items": [{
                "equipment_id": str(i["equipment_id"]), 
                "quantity": i["quantity"], 
                "price_php": i["price_cents_at_rental"]/100.0,
                "equipment_name": i.get("equipment_name", "Unknown Equipment")
            } for i in doc["items"]],
            "start_date": doc["start_date"],
            "due_date": doc["due_date"],
            "returned": doc.get("returned", False),
            "status": doc.get("status", "pending"),
            "rating": doc.get("rating"),
            "review": doc.get("review"),
            "total_php": doc.get("total_price_cents", 0)/100.0,
            "duration_days": doc.get("duration_days", 1),
            "picked_up_at": doc.get("picked_up_at"),
            "cancelled_at": doc.get("cancelled_at"),
            "cancelled_reason": doc.get("cancelled_reason"),
            "created_at": doc.get("created_at")
        })
    return out

# Get single rental
@router.get("/{rental_id}")
async def get_rental(rental_id: str, current=Depends(get_current_user)):
    rental = await db.rentals.find_one({"_id": to_oid(rental_id)})
    if not rental:
        raise HTTPException(status_code=404, detail="Rental not found")
    
    # Check permissions
    if str(rental["student_id"]) != current["id"] and current["role"] not in ["manager", "staff"]:
        raise HTTPException(status_code=403, detail="Not authorized to view this rental")
    
    return {
        "id": str(rental["_id"]),
        "student_id": str(rental["student_id"]),
        "student_name": rental.get("student_name", ""),
        "student_email": rental.get("student_email", ""),
        "items": [{
            "equipment_id": str(i["equipment_id"]), 
            "quantity": i["quantity"], 
            "price_php": i["price_cents_at_rental"]/100.0,
            "equipment_name": i.get("equipment_name", "Unknown Equipment")
        } for i in rental["items"]],
        "start_date": rental["start_date"],
        "due_date": rental["due_date"],
        "returned": rental.get("returned", False),
        "status": rental.get("status", "pending"),
        "rating": rental.get("rating"),
        "review": rental.get("review"),
        "total_php": rental.get("total_price_cents", 0)/100.0,
        "duration_days": rental.get("duration_days", 1),
        "picked_up_at": rental.get("picked_up_at"),
        "cancelled_at": rental.get("cancelled_at"),
        "cancelled_reason": rental.get("cancelled_reason"),
        "created_at": rental.get("created_at")
    }

# Cancel rental - UPDATED
@router.post("/{rental_id}/cancel")
async def cancel_rental(
    rental_id: str, 
    payload: CancelRental = None, 
    current=Depends(get_current_user)
):
    rental = await db.rentals.find_one({"_id": to_oid(rental_id)})
    if not rental:
        raise HTTPException(status_code=404, detail="Rental not found")
    
    # Check if already returned or cancelled
    if rental.get("returned"):
        raise HTTPException(status_code=400, detail="Already returned")
    if rental.get("status") == "cancelled":
        raise HTTPException(status_code=400, detail="Already cancelled")
    
    # Check permissions and conditions
    can_cancel = False
    cancel_reason = payload.reason if payload and payload.reason else "Cancelled by user"
    current_status = rental.get("status", "pending")
    
    # Student can cancel only if status is "pending"
    if current["role"] == "student":
        if str(rental["student_id"]) != current["id"]:
            raise HTTPException(status_code=403, detail="Not your rental")
        if current_status != "pending":
            raise HTTPException(status_code=400, detail="Can only cancel pending rentals")
        can_cancel = True
        cancel_reason = "Cancelled by student"
    
    # Manager/staff can cancel any rental except "rented"
    elif current["role"] in ["manager", "staff"]:
        if current_status == "rented":
            raise HTTPException(status_code=400, detail="Cannot cancel a rental that is already rented. Please use return instead.")
        can_cancel = True
        cancel_reason = payload.reason if payload and payload.reason else f"Cancelled by {current['role']}"
    
    if not can_cancel:
        raise HTTPException(status_code=403, detail="Cannot cancel this rental")
    
    # Return available_count back to equipment
    for it in rental["items"]:
        await db.equipment.update_one(
            {"_id": it["equipment_id"]}, 
            {"$inc": {"available_count": it["quantity"]}}
        )
    
    updates = {
        "status": "cancelled",
        "cancelled_at": now_utc(),
        "cancelled_reason": cancel_reason,
        "last_updated": now_utc()
    }
    
    await db.rentals.update_one({"_id": to_oid(rental_id)}, {"$set": updates})
    
    return {
        "message": "Rental cancelled successfully",
        "status": "cancelled",
        "rental_id": str(rental["_id"])
    }

# Update rental status (for staff/managers) - NEW
@router.patch("/{rental_id}/status")
async def update_rental_status(
    rental_id: str, 
    status_update: UpdateRentalStatus, 
    current=Depends(get_current_user)
):
    if current["role"] not in ["manager", "staff"]:
        raise HTTPException(status_code=403, detail="Only staff or manager can update rental status")
    
    rental = await db.rentals.find_one({"_id": to_oid(rental_id)})
    if not rental:
        raise HTTPException(status_code=404, detail="Rental not found")
    
    new_status = status_update.status
    if not new_status:
        raise HTTPException(status_code=400, detail="Status is required")
    
    # Validate status transition
    valid_statuses = ["pending", "approved", "rented", "returned", "completed", "cancelled"]
    if new_status not in valid_statuses:
        raise HTTPException(status_code=400, detail=f"Invalid status. Must be one of: {', '.join(valid_statuses)}")
    
    current_status = rental.get("status", "pending")
    
    # Special handling for "rented" status (when student picks up)
    if new_status == "rented":
        # Set picked_up_at time
        updates = {
            "status": new_status,
            "picked_up_at": now_utc(),
            "last_updated": now_utc()
        }
    
    # Special handling for "cancelled" status
    elif new_status == "cancelled":
        if current_status == "rented":
            raise HTTPException(status_code=400, detail="Cannot cancel a rental that is already rented")
        
        # Return available_count back to equipment
        for it in rental["items"]:
            await db.equipment.update_one(
                {"_id": it["equipment_id"]}, 
                {"$inc": {"available_count": it["quantity"]}}
            )
        
        updates = {
            "status": new_status,
            "cancelled_at": now_utc(),
            "cancelled_reason": status_update.cancelled_reason or f"Cancelled by {current['role']}",
            "last_updated": now_utc()
        }
    
    # For "returned" or "completed"
    elif new_status in ["returned", "completed"]:
        if current_status != "rented":
            raise HTTPException(status_code=400, detail="Can only return rented equipment")
        
        # Return available_count back to equipment
        for it in rental["items"]:
            await db.equipment.update_one(
                {"_id": it["equipment_id"]}, 
                {"$inc": {"available_count": it["quantity"]}}
            )
        
        updates = {
            "status": new_status,
            "returned": True,
            "returned_at": now_utc(),
            "last_updated": now_utc()
        }
    
    # For other status changes
    else:
        updates = {
            "status": new_status,
            "last_updated": now_utc()
        }
    
    await db.rentals.update_one({"_id": to_oid(rental_id)}, {"$set": updates})
    
    return {"message": f"Rental status updated to {new_status}", "status": new_status}

# Auto-cancel pending rentals (for cron job or manual trigger) - NEW
@router.post("/auto-cancel-expired")
async def auto_cancel_expired_rentals(current=Depends(get_current_user)):
    if current["role"] not in ["manager", "staff"]:
        raise HTTPException(status_code=403, detail="Only staff or manager can trigger auto-cancel")
    
    # Find rentals that are pending and started more than 2 hours ago
    two_hours_ago = now_utc() - timedelta(hours=2)
    
    expired_rentals = []
    cursor = db.rentals.find({
        "status": "pending",
        "start_date": {"$lt": two_hours_ago}
    })
    
    async for rental in cursor:
        # Return available_count back to equipment
        for it in rental["items"]:
            await db.equipment.update_one(
                {"_id": it["equipment_id"]}, 
                {"$inc": {"available_count": it["quantity"]}}
            )
        
        # Update rental status
        await db.rentals.update_one(
            {"_id": rental["_id"]},
            {"$set": {
                "status": "cancelled",
                "cancelled_at": now_utc(),
                "cancelled_reason": "Auto-cancelled: Not picked up within 2 hours",
                "last_updated": now_utc()
            }}
        )
        
        expired_rentals.append(str(rental["_id"]))
    
    return {
        "message": f"Auto-cancelled {len(expired_rentals)} expired rentals",
        "cancelled_rentals": expired_rentals
    }

# Update rental (general endpoint) - NEW
@router.patch("/{rental_id}")
async def update_rental(
    rental_id: str, 
    updates: dict, 
    current=Depends(get_current_user)
):
    rental = await db.rentals.find_one({"_id": to_oid(rental_id)})
    if not rental:
        raise HTTPException(status_code=404, detail="Rental not found")
    
    # Check permissions
    if str(rental["student_id"]) != current["id"] and current["role"] not in ["manager", "staff"]:
        raise HTTPException(status_code=403, detail="Not authorized to update this rental")
    
    # Students can only update their own rentals if status is pending
    if current["role"] == "student":
        if rental.get("status") != "pending":
            raise HTTPException(status_code=400, detail="Can only update pending rentals")
        
        # Students can only update certain fields
        allowed_fields = ["start_date", "duration_days"]
        filtered_updates = {k: v for k, v in updates.items() if k in allowed_fields}
        
        if not filtered_updates:
            raise HTTPException(status_code=400, detail="No allowed fields to update")
        
        updates = filtered_updates
    
    # Add last_updated timestamp
    updates["last_updated"] = now_utc()
    
    await db.rentals.update_one({"_id": to_oid(rental_id)}, {"$set": updates})
    
    return {"message": "Rental updated successfully"}

# ========== DELETE RENTAL ENDPOINT ==========
@router.delete("/{rental_id}")
async def delete_rental(rental_id: str, current=Depends(get_current_user)):
    """Delete a rental (manager only or owner if cancelled/returned)"""
    rental = await db.rentals.find_one({"_id": to_oid(rental_id)})
    if not rental:
        raise HTTPException(status_code=404, detail="Rental not found")
    
    # Check permissions - student can delete their own cancelled/returned rentals
    is_owner = str(rental["student_id"]) == current["id"]
    
    if not is_owner and current["role"] not in ["manager", "staff"]:
        raise HTTPException(status_code=403, detail="Not authorized to delete this rental")
    
    # Check if rental can be deleted
    allowed_statuses = ["cancelled", "completed", "returned"]
    current_status = rental.get("status", "pending")
    
    if current_status not in allowed_statuses:
        raise HTTPException(
            status_code=400, 
            detail=f"Can only delete rentals with status: {', '.join(allowed_statuses)}"
        )
    
    # Only students can delete their own rentals if they're cancelled/returned
    if is_owner and current["role"] == "student" and current_status not in ["cancelled", "completed", "returned"]:
        raise HTTPException(
            status_code=403,
            detail="Students can only delete their own cancelled or returned rentals"
        )
    
    # Delete from database
    result = await db.rentals.delete_one({"_id": to_oid(rental_id)})
    
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Rental not found")
    
    return {"message": "Rental deleted successfully"}

# Check for auto-cancel on every rental list request
@router.get("/check/auto-cancel")
async def check_auto_cancel(current=Depends(get_current_user)):
    """Check for and auto-cancel expired rentals"""
    if current["role"] not in ["manager", "staff", "student"]:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    try:
        # Find rentals that are pending and started more than 2 hours ago
        two_hours_ago = now_utc() - timedelta(hours=2)
        
        expired_rentals = []
        # Only check user's own rentals if student
        if current["role"] == "student":
            query = {
                "student_id": to_oid(current["id"]),
                "status": "pending",
                "start_date": {"$lt": two_hours_ago}
            }
        else:
            query = {
                "status": "pending",
                "start_date": {"$lt": two_hours_ago}
            }
        
        cursor = db.rentals.find(query)
        
        async for rental in cursor:
            # Return available_count back to equipment
            for item in rental.get("items", []):
                await db.equipment.update_one(
                    {"_id": item["equipment_id"]}, 
                    {"$inc": {"available_count": item.get("quantity", 0)}}
                )
            
            # Update rental status
            await db.rentals.update_one(
                {"_id": rental["_id"]},
                {"$set": {
                    "status": "cancelled",
                    "cancelled_at": now_utc(),
                    "cancelled_reason": "Auto-cancelled: Not picked up within 2 hours",
                    "last_updated": now_utc()
                }}
            )
            
            expired_rentals.append(str(rental["_id"]))
        
        if expired_rentals:
            print(f"[AUTO-CANCEL] Cancelled {len(expired_rentals)} expired rentals: {expired_rentals}")
            return {
                "message": f"Auto-cancelled {len(expired_rentals)} expired rentals",
                "cancelled_rentals": expired_rentals,
                "count": len(expired_rentals)
            }
        
        return {"message": "No expired rentals found", "count": 0}
        
    except Exception as e:
        print(f"[AUTO-CANCEL ERROR] {e}")
        raise HTTPException(status_code=500, detail=f"Error auto-cancelling rentals: {str(e)}")

