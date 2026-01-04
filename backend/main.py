# main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles  # Add this import
import uvicorn
from routers import users, equipment, cart, rentals
from db import db

app = FastAPI(title="Renting Platform Backend")

# Add CORS middleware so frontend can call your API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # for development only; replace with your frontend URL in production
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve uploaded files
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")  # Add this line

# Include all routers
app.include_router(users.router)
app.include_router(equipment.router)
app.include_router(cart.router)
app.include_router(rentals.router)

@app.on_event("startup")
async def startup():
    # Ensure unique index for email
    await db.users.create_index("email", unique=True)
    print("DB connected, indexes ensured.")

# Optional root endpoint to test backend
@app.get("/")
async def root():
    return {"message": "Backend is running"}

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)