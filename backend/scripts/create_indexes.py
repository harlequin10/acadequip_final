import asyncio
from db import db

async def create_indexes():
    # Ensure email is unique
    await db.users.create_index("email", unique=True)
    # Ensure student_id is unique when present (sparse index)
    await db.users.create_index("student_id", unique=True, sparse=True)
    print("Indexes created: email (unique), student_id (unique, sparse)")

if __name__ == "__main__":
    asyncio.run(create_indexes())