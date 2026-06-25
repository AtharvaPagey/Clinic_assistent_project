import asyncio
import certifi
import os
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()

async def test():
    client = AsyncIOMotorClient(os.getenv("MONGODB_URL"), tlsCAFile=certifi.where())
    doc = await client["clinic_db"]["symptoms"].find_one({})
    print("SUCCESS:", doc.get("name") if doc else "empty")

asyncio.run(test())