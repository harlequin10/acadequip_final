# routers/cart.py - FIXED VERSION
from fastapi import APIRouter, Depends, HTTPException
from auth import get_current_user
from db import db
from models import CartItem
from utils import to_oid
from datetime import datetime
from typing import List

router = APIRouter(prefix="/cart", tags=["cart"])

@router.get("/")
async def get_cart(current=Depends(get_current_user)):
    if current["role"] != "student":
        raise HTTPException(status_code=403, detail="Only students have carts")
    
    cart = await db.carts.find_one({"student_id": to_oid(current["id"])})
    if not cart:
        return {"student_id": current["id"], "items": []}
    
    # Return items with equipment_id as string
    items = []
    for item in cart.get("items", []):
        items.append({
            "equipment_id": str(item["equipment_id"]),
            "quantity": item["quantity"]
        })
    
    return {"student_id": current["id"], "items": items}

@router.post("/add")
async def add_to_cart(payload: CartItem, current=Depends(get_current_user)):
    if current["role"] != "student":
        raise HTTPException(status_code=403, detail="Only students can add to cart")
    
    # Validate equipment exists
    eq = await db.equipment.find_one({"_id": to_oid(payload.equipment_id)})
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment not found")
    
    # Check availability
    if payload.quantity > eq.get("available_count", 0):
        raise HTTPException(status_code=400, detail="Not enough items available")
    
    # Find or create cart
    cart = await db.carts.find_one({"student_id": to_oid(current["id"])})
    if not cart:
        new_cart = {
            "student_id": to_oid(current["id"]), 
            "items": [{
                "equipment_id": to_oid(payload.equipment_id),
                "quantity": payload.quantity
            }], 
            "updated_at": datetime.utcnow()
        }
        await db.carts.insert_one(new_cart)
        return {"msg": "Item added to cart"}
    
    # Update existing cart
    found = False
    for item in cart["items"]:
        if str(item["equipment_id"]) == payload.equipment_id:
            new_quantity = item["quantity"] + payload.quantity
            # Check if new total exceeds availability
            if new_quantity > eq.get("available_count", 0):
                raise HTTPException(status_code=400, detail="Not enough items available")
            item["quantity"] = new_quantity
            found = True
            break
    
    if not found:
        cart["items"].append({
            "equipment_id": to_oid(payload.equipment_id), 
            "quantity": payload.quantity
        })
    
    await db.carts.update_one(
        {"_id": cart["_id"]}, 
        {"$set": {"items": cart["items"], "updated_at": datetime.utcnow()}}
    )
    return {"msg": "Item added to cart"}

@router.post("/remove")
async def remove_from_cart(payload: CartItem, current=Depends(get_current_user)):
    if current["role"] != "student":
        raise HTTPException(status_code=403, detail="Only students can remove from cart")
    
    cart = await db.carts.find_one({"student_id": to_oid(current["id"])})
    if not cart or not cart.get("items"):
        raise HTTPException(status_code=400, detail="Cart is empty")
    
    # Convert payload equipment_id to ObjectId for comparison
    payload_oid = to_oid(payload.equipment_id)
    
    new_items = []
    item_found = False
    
    for item in cart["items"]:
        if item["equipment_id"] == payload_oid:
            item_found = True
            # If removing fewer than total quantity, reduce quantity
            if item["quantity"] > payload.quantity:
                item["quantity"] -= payload.quantity
                new_items.append(item)
            # If removing all or more, don't add to new_items (remove completely)
            else:
                # Item is removed, don't add to new_items
                continue
        else:
            new_items.append(item)
    
    if not item_found:
        raise HTTPException(status_code=404, detail="Item not found in cart")
    
    # Update cart
    if new_items:
        await db.carts.update_one(
            {"_id": cart["_id"]}, 
            {"$set": {"items": new_items, "updated_at": datetime.utcnow()}}
        )
    else:
        # If cart is empty, delete it
        await db.carts.delete_one({"_id": cart["_id"]})
    
    return {"msg": "Item removed from cart"}

@router.post("/clear")
async def clear_cart(current=Depends(get_current_user)):
    if current["role"] != "student":
        raise HTTPException(status_code=403, detail="Only students can clear cart")
    
    result = await db.carts.delete_one({"student_id": to_oid(current["id"])})
    
    if result.deleted_count > 0:
        return {"msg": "Cart cleared successfully"}
    else:
        return {"msg": "Cart was already empty"}

@router.post("/remove-item/{equipment_id}")
async def remove_item_completely(equipment_id: str, current=Depends(get_current_user)):
    """Remove item completely from cart regardless of quantity"""
    if current["role"] != "student":
        raise HTTPException(status_code=403, detail="Only students can remove from cart")
    
    cart = await db.carts.find_one({"student_id": to_oid(current["id"])})
    if not cart or not cart.get("items"):
        raise HTTPException(status_code=400, detail="Cart is empty")
    
    # Convert equipment_id to ObjectId
    equipment_oid = to_oid(equipment_id)
    
    # Filter out the item
    new_items = [item for item in cart["items"] if item["equipment_id"] != equipment_oid]
    
    # Check if item was actually removed
    if len(new_items) == len(cart["items"]):
        raise HTTPException(status_code=404, detail="Item not found in cart")
    
    # Update cart
    if new_items:
        await db.carts.update_one(
            {"_id": cart["_id"]}, 
            {"$set": {"items": new_items, "updated_at": datetime.utcnow()}}
        )
    else:
        # If cart is empty, delete it
        await db.carts.delete_one({"_id": cart["_id"]})
    
    return {"msg": "Item completely removed from cart"}

@router.get("/total")
async def get_cart_total(current=Depends(get_current_user)):
    """Get the total cost of items in cart"""
    if current["role"] != "student":
        raise HTTPException(status_code=403, detail="Only students have carts")
    
    cart = await db.carts.find_one({"student_id": to_oid(current["id"])})
    if not cart:
        return {"total": 0.0, "item_count": 0}
    
    total = 0.0
    item_count = 0
    
    for item in cart.get("items", []):
        eq = await db.equipment.find_one({"_id": item["equipment_id"]})
        if eq:
            # Convert price_cents to PHP
            price_php = eq.get("price_cents", 0) / 100.0
            total += price_php * item["quantity"]
        item_count += item["quantity"]
    
    return {"total": total, "item_count": item_count}

@router.get("/count")
async def get_cart_item_count(current=Depends(get_current_user)):
    """Get total number of items in cart"""
    if current["role"] != "student":
        raise HTTPException(status_code=403, detail="Only students have carts")
    
    cart = await db.carts.find_one({"student_id": to_oid(current["id"])})
    if not cart:
        return {"item_count": 0}
    
    item_count = sum(item["quantity"] for item in cart.get("items", []))
    return {"item_count": item_count}