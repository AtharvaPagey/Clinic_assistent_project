import os
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()

MONGODB_URL = os.getenv("MONGODB_URL")
DATABASE_NAME = os.getenv("DATABASE_NAME", "ai_cdss")

_client = None

def get_client():
    global _client
    if _client is None:
        _client = AsyncIOMotorClient(MONGODB_URL)
    return _client

def get_database():
    return get_client()[DATABASE_NAME]

def get_collection(collection_name: str):
    return get_client()[DATABASE_NAME][collection_name]