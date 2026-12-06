
import os
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.errors import PyMongoError

# Load environment variables from backend/.env
BASE_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BASE_DIR / ".env")

MONGODB_URI = os.getenv("MONGODB_URI")
DATABASE_NAME = os.getenv("MONGODB_DB", "soil_assessment_db")

_client = None


def get_database():
    global _client

    if not MONGODB_URI:
        raise RuntimeError(
            "MONGODB_URI is missing from backend/.env"
        )

    if _client is None:
        _client = MongoClient(
            MONGODB_URI,
            serverSelectionTimeoutMS=5000
        )
        _client.admin.command("ping")

    return _client[DATABASE_NAME]


def get_soil_collection():
    return get_database()["soil_samples"]


def get_users_collection():
    return get_database()["users"]


def get_auth_sessions_collection():
    return get_database()["auth_sessions"]


def test_connection():
    try:
        get_database()
        print("MongoDB connected successfully!")
        return True
    except (PyMongoError, RuntimeError) as error:
        print(f"MongoDB connection failed: {error}")
        return False


def setup_database():
    database = get_database()
    collection = database["soil_samples"]

    collection.create_index(
        "sampleId",
        unique=True
    )

    collection.create_index("timestamp")

    database["users"].create_index("email", unique=True)
    database["auth_sessions"].create_index("token_hash", unique=True)
    database["auth_sessions"].create_index("user_id")
    database["auth_sessions"].create_index("family_id")
    database["auth_sessions"].create_index("expires_at", expireAfterSeconds=0)

    print("Soil sample indexes created!")


if __name__ == "__main__":
    test_connection()
    setup_database()