# main.py - UPDATED WITH LATEFEES
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import uvicorn
from routers import users, equipment, cart, rentals, latefees
from db import db

app = FastAPI(title="Renting Platform Backend")

# Add CORS middleware so frontend can call your API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve uploaded files
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

# Include all routers
app.include_router(users.router)
app.include_router(equipment.router)
app.include_router(cart.router)
app.include_router(rentals.router)
app.include_router(latefees.router)  # ADD THIS LINE

@app.on_event("startup")
async def startup():
    # Ensure unique index for email
    await db.users.create_index("email", unique=True)
    
    # Create late fee collections indexes
    await db.latefee_config.create_index("updated_at")
    await db.latefee_payments.create_index("rental_id")
    await db.latefee_payments.create_index("payment_date")
    await db.latefee_waivers.create_index("rental_id")
    await db.latefee_waivers.create_index("waived_at")
    
    print("DB connected, indexes ensured.")

# Optional root endpoint to test backend
@app.get("/")
async def root():
    return {"message": "Backend is running"}

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)