# routers/latefees.py - COMPLETE LATE FEE MANAGEMENT
from fastapi import APIRouter, Depends, HTTPException
from auth import get_current_user
from db import db
from utils import to_oid, now_utc
from datetime import datetime, timedelta
from typing import List, Optional
from pydantic import BaseModel
import math

router = APIRouter(prefix="/latefees", tags=["latefees"])

# Models
class LateFeeConfig(BaseModel):
    daily_fee_php: float = 50.0
    grace_period_hours: int = 2
    max_fee_php: float = 500.0

class PaymentRequest(BaseModel):
    rental_id: str
    amount_php: float
    payment_method: str = "cash"
    notes: Optional[str] = None

class WaiveRequest(BaseModel):
    rental_id: str
    reason: str
    percentage: float = 100.0

# Helper function to calculate late fee
async def calculate_late_fee_for_rental(rental):
    """Calculate late fee for a rental"""
    if not rental.get("due_date"):
        return 0, 0
    
    due_date = rental["due_date"]
    returned_date = rental.get("returned_at", now_utc())
    
    # Add grace period (2 hours)
    grace_period = timedelta(hours=2)
    due_date_with_grace = due_date + grace_period
    
    if returned_date <= due_date_with_grace:
        return 0, 0  # Not late
    
    # Calculate days late (round up)
    time_late = returned_date - due_date_with_grace
    days_late = math.ceil(time_late.total_seconds() / (24 * 3600))
    
    if days_late <= 0:
        return 0, 0
    
    # Get late fee config
    config_doc = await db.latefee_config.find_one({})
    if not config_doc:
        config_doc = {
            "daily_fee_php": 50.0,
            "grace_period_hours": 2,
            "max_fee_php": 500.0,
            "updated_at": now_utc()
        }
        await db.latefee_config.insert_one(config_doc)
    
    daily_fee = config_doc.get("daily_fee_php", 50.0)
    max_fee = config_doc.get("max_fee_php", 500.0)
    
    # Calculate fee
    total_fee = min(days_late * daily_fee, max_fee)
    
    return days_late, total_fee

# Get all rentals with late fees
@router.get("/overdue")
async def get_overdue_rentals(current=Depends(get_current_user)):
    if current["role"] not in ["manager", "staff"]:
        raise HTTPException(status_code=403, detail="Only staff or manager can view overdue rentals")
    
    # Get all rented and overdue rentals
    current_time = now_utc()
    overdue_rentals = []
    
    # Find rentals that are rented and overdue
    cursor = db.rentals.find({
        "status": "rented",
        "due_date": {"$lt": current_time}
    })
    
    async for rental in cursor:
        # Calculate days overdue
        due_date = rental.get("due_date")
        if not due_date:
            continue
            
        days_overdue = max(0, (current_time - due_date).days)
        if days_overdue > 0:
            # Calculate estimated late fee
            daily_fee = 50.0  # Default
            config_doc = await db.latefee_config.find_one({})
            if config_doc:
                daily_fee = config_doc.get("daily_fee_php", 50.0)
            
            estimated_fee = min(days_overdue * daily_fee, 500.0)
            
            # Get student info
            student = await db.users.find_one({"_id": rental["student_id"]})
            student_name = f"{student.get('first_name', '')} {student.get('last_name', '')}" if student else "Unknown"
            
            # Get equipment names
            equipment_names = []
            for item in rental.get("items", []):
                eq = await db.equipment.find_one({"_id": item.get("equipment_id")})
                if eq:
                    equipment_names.append(eq.get("name", "Unknown"))
            
            overdue_rentals.append({
                "rental_id": str(rental["_id"]),
                "student_id": str(rental["student_id"]),
                "student_name": student_name,
                "student_email": rental.get("student_email", ""),
                "equipment": equipment_names,
                "start_date": rental.get("start_date"),
                "due_date": rental.get("due_date"),
                "days_overdue": days_overdue,
                "estimated_fee_php": estimated_fee,
                "items": rental.get("items", []),
                "total_price_php": rental.get("total_price_cents", 0) / 100
            })
    
    return overdue_rentals

# Get rentals with actual late fees (returned late)
@router.get("/late")
async def get_late_rentals(current=Depends(get_current_user)):
    if current["role"] not in ["manager", "staff"]:
        raise HTTPException(status_code=403, detail="Only staff or manager can view late rentals")
    
    # Find rentals that were returned late (completed with late fees)
    cursor = db.rentals.find({
        "status": "completed",
        "returned_at": {"$exists": True},
        "due_date": {"$exists": True}
    })
    
    late_rentals = []
    async for rental in cursor:
        # Check if it was late
        due_date = rental.get("due_date")
        returned_date = rental.get("returned_at")
        
        if not due_date or not returned_date:
            continue
        
        # Calculate days late
        days_late, fee_php = await calculate_late_fee_for_rental(rental)
        
        if days_late > 0:
            # Check if fee was paid
            payment = await db.latefee_payments.find_one({
                "rental_id": rental["_id"]
            })
            
            # Get student info
            student = await db.users.find_one({"_id": rental["student_id"]})
            student_name = f"{student.get('first_name', '')} {student.get('last_name', '')}" if student else "Unknown"
            
            # Get equipment names
            equipment_names = []
            for item in rental.get("items", []):
                eq = await db.equipment.find_one({"_id": item.get("equipment_id")})
                if eq:
                    equipment_names.append(eq.get("name", "Unknown"))
            
            late_rentals.append({
                "rental_id": str(rental["_id"]),
                "student_id": str(rental["student_id"]),
                "student_name": student_name,
                "student_email": rental.get("student_email", ""),
                "equipment": equipment_names,
                "start_date": rental.get("start_date"),
                "due_date": rental.get("due_date"),
                "returned_date": rental.get("returned_at"),
                "days_late": days_late,
                "late_fee_php": fee_php,
                "paid_amount_php": payment.get("amount_php", 0) if payment else 0,
                "payment_method": payment.get("payment_method", "") if payment else "",
                "payment_date": payment.get("payment_date") if payment else None,
                "is_paid": bool(payment),
                "items": rental.get("items", []),
                "total_price_php": rental.get("total_price_cents", 0) / 100
            })
    
    return late_rentals

# Get late fee configuration
@router.get("/config")
async def get_latefee_config(current=Depends(get_current_user)):
    if current["role"] not in ["manager", "staff"]:
        raise HTTPException(status_code=403, detail="Only staff or manager can view config")
    
    config = await db.latefee_config.find_one({})
    if not config:
        config = {
            "daily_fee_php": 50.0,
            "grace_period_hours": 2,
            "max_fee_php": 500.0,
            "updated_at": now_utc()
        }
        await db.latefee_config.insert_one(config)
    
    return config

# Update late fee configuration
@router.put("/config")
async def update_latefee_config(config: LateFeeConfig, current=Depends(get_current_user)):
    if current["role"] != "manager":
        raise HTTPException(status_code=403, detail="Only manager can update config")
    
    existing = await db.latefee_config.find_one({})
    update_data = {
        "daily_fee_php": config.daily_fee_php,
        "grace_period_hours": config.grace_period_hours,
        "max_fee_php": config.max_fee_php,
        "updated_at": now_utc(),
        "updated_by": current.get("email", "unknown")
    }
    
    if existing:
        await db.latefee_config.update_one(
            {"_id": existing["_id"]},
            {"$set": update_data}
        )
    else:
        await db.latefee_config.insert_one(update_data)
    
    return {"message": "Late fee configuration updated", "config": update_data}

# Process late fee payment
@router.post("/pay")
async def process_latefee_payment(payment: PaymentRequest, current=Depends(get_current_user)):
    if current["role"] not in ["manager", "staff"]:
        raise HTTPException(status_code=403, detail="Only staff or manager can process payments")
    
    # Get rental
    rental = await db.rentals.find_one({"_id": to_oid(payment.rental_id)})
    if not rental:
        raise HTTPException(status_code=404, detail="Rental not found")
    
    # Calculate late fee
    days_late, total_fee = await calculate_late_fee_for_rental(rental)
    
    if days_late == 0:
        raise HTTPException(status_code=400, detail="This rental has no late fee")
    
    # Record payment
    payment_data = {
        "rental_id": to_oid(payment.rental_id),
        "student_id": rental["student_id"],
        "amount_php": payment.amount_php,
        "payment_method": payment.payment_method,
        "notes": payment.notes,
        "processed_by": current.get("email", "unknown"),
        "payment_date": now_utc(),
        "created_at": now_utc()
    }
    
    await db.latefee_payments.insert_one(payment_data)
    
    # Update rental status if fully paid
    existing_payments = await db.latefee_payments.find({
        "rental_id": to_oid(payment.rental_id)
    }).to_list(length=100)
    
    total_paid = sum(p["amount_php"] for p in existing_payments)
    
    if total_paid >= total_fee:
        # Mark as fully paid
        await db.rentals.update_one(
            {"_id": to_oid(payment.rental_id)},
            {"$set": {"late_fee_paid": True, "late_fee_paid_at": now_utc()}}
        )
    
    return {
        "message": "Payment recorded",
        "payment": payment_data,
        "days_late": days_late,
        "total_fee_php": total_fee,
        "total_paid_php": total_paid,
        "remaining_php": max(0, total_fee - total_paid)
    }

# Waive late fee
@router.post("/waive")
async def waive_latefee(waive: WaiveRequest, current=Depends(get_current_user)):
    if current["role"] != "manager":
        raise HTTPException(status_code=403, detail="Only manager can waive fees")
    
    # Get rental
    rental = await db.rentals.find_one({"_id": to_oid(waive.rental_id)})
    if not rental:
        raise HTTPException(status_code=404, detail="Rental not found")
    
    # Calculate late fee
    days_late, total_fee = await calculate_late_fee_for_rental(rental)
    
    if days_late == 0:
        raise HTTPException(status_code=400, detail="This rental has no late fee")
    
    # Record waiver
    waiver_amount = total_fee * (waive.percentage / 100)
    waiver_data = {
        "rental_id": to_oid(waive.rental_id),
        "student_id": rental["student_id"],
        "waived_amount_php": waiver_amount,
        "waived_percentage": waive.percentage,
        "reason": waive.reason,
        "waived_by": current.get("email", "unknown"),
        "waived_at": now_utc(),
        "created_at": now_utc()
    }
    
    await db.latefee_waivers.insert_one(waiver_data)
    
    # Mark rental as waived
    await db.rentals.update_one(
        {"_id": to_oid(waive.rental_id)},
        {"$set": {"late_fee_waived": True, "late_fee_waived_at": now_utc()}}
    )
    
    return {
        "message": f"Late fee waived ({waive.percentage}%)",
        "waiver": waiver_data,
        "days_late": days_late,
        "original_fee_php": total_fee,
        "waived_amount_php": waiver_amount
    }

# Get payments for a rental
@router.get("/payments/{rental_id}")
async def get_rental_payments(rental_id: str, current=Depends(get_current_user)):
    if current["role"] not in ["manager", "staff"]:
        raise HTTPException(status_code=403, detail="Only staff or manager can view payments")
    
    payments = await db.latefee_payments.find({
        "rental_id": to_oid(rental_id)
    }).to_list(length=100)
    
    waivers = await db.latefee_waivers.find({
        "rental_id": to_oid(rental_id)
    }).to_list(length=100)
    
    return {
        "payments": [{
            "id": str(p["_id"]),
            "amount_php": p.get("amount_php", 0),
            "payment_method": p.get("payment_method", ""),
            "notes": p.get("notes", ""),
            "processed_by": p.get("processed_by", ""),
            "payment_date": p.get("payment_date")
        } for p in payments],
        "waivers": [{
            "id": str(w["_id"]),
            "waived_amount_php": w.get("waived_amount_php", 0),
            "waived_percentage": w.get("waived_percentage", 0),
            "reason": w.get("reason", ""),
            "waived_by": w.get("waived_by", ""),
            "waived_at": w.get("waived_at")
        } for w in waivers]
    }

# Get late fee statistics
@router.get("/statistics")
async def get_latefee_statistics(current=Depends(get_current_user)):
    if current["role"] not in ["manager", "staff"]:
        raise HTTPException(status_code=403, detail="Only staff or manager can view statistics")
    
    # Get all completed rentals
    cursor = db.rentals.find({"status": "completed"})
    
    total_late_fees = 0
    total_collected = 0
    total_waived = 0
    total_outstanding = 0
    
    async for rental in cursor:
        days_late, fee_php = await calculate_late_fee_for_rental(rental)
        
        if days_late > 0:
            total_late_fees += fee_php
            
            # Check payments
            payments = await db.latefee_payments.find({
                "rental_id": rental["_id"]
            }).to_list(length=100)
            
            paid_amount = sum(p["amount_php"] for p in payments)
            total_collected += paid_amount
            
            # Check waivers
            waivers = await db.latefee_waivers.find({
                "rental_id": rental["_id"]
            }).to_list(length=100)
            
            waived_amount = sum(w["waived_amount_php"] for w in waivers)
            total_waived += waived_amount
            
            # Calculate outstanding
            total_outstanding += max(0, fee_php - paid_amount - waived_amount)
    
    return {
        "total_late_fees_php": total_late_fees,
        "total_collected_php": total_collected,
        "total_waived_php": total_waived,
        "total_outstanding_php": total_outstanding,
        "total_rentals_with_late_fees": await db.rentals.count_documents({
            "status": "completed",
            "returned_at": {"$exists": True},
            "due_date": {"$exists": True}
        })
    }