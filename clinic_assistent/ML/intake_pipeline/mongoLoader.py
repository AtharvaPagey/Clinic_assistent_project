import json
from json import JSONDecodeError
from pymongo.errors import BulkWriteError, PyMongoError
from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi
from dotenv import load_dotenv
import os

load_dotenv()


class MongoLoader:
    def __init__(
        self,
        db_name: str = "ai_cdss",
    ):
        self.client = MongoClient(os.getenv("MONGO_URI"), server_api=ServerApi("1"))
        self.db = self.client[db_name]

    def loadCollection(self, filePath: str, collectionName: str):
        try:
            with open(filePath, "r") as f:
                data = json.load(f)
        except FileNotFoundError:
            print(f"ERROR: file not found: {filePath}")
            return
        except JSONDecodeError as e:
            print(f"ERROR: invalid json: {filePath} : {str(e)}")
            return
        except Exception as e:
            print(f"ERROR: Unexpected file error -> {e}")
            return

        try:
            collection = self.db[collectionName]
            collection.delete_many({})

            collection.insert_many(data, ordered=False)
            collection.create_index("cui", unique=False)
            print("INFO: Inserted Data successfully!")
        except BulkWriteError as e:
            print("ERROR: bulk write issue")
            print(e.details)
        except PyMongoError as e:
            print(f"ERROR: MongoDB error: {str(e)}")
        except Exception as e:
            print(f"ERROR: unexpected DB error: {str(e)}")

    def close(self):
        self.client.close()


if __name__ == "__main__":
    diseasePath: str = "data/diseases.json"
    symptomPath: str = "data/symptoms.json"
    findingPath: str = "data/findings.json"

    mongo = MongoLoader()
    mongo.loadCollection(filePath=diseasePath, collectionName="diseases")
    mongo.loadCollection(filePath=symptomPath, collectionName="symptoms")
    mongo.loadCollection(filePath=findingPath, collectionName="findings")
    mongo.close()
