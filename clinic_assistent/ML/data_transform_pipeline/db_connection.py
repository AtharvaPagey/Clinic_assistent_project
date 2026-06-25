import os
from neo4j import GraphDatabase
from neo4j.exceptions import AuthError, ServiceUnavailable, ClientError


class connection:
    def __init__(self):
        self.URI = os.getenv('URI')
        self.AUTH = os.getenv('AUTH')
        self.DB = os.getenv('DB_NAME')

    def check_connection(self):
        try:
            driver = GraphDatabase.driver(self.URI, auth=self.AUTH, connection_timeout=10)
            driver.verify_connectivity()
            print("Connected!")

            with driver.session(database=self.DB) as session:
                result = session.run("SHOW DATABASES")
                if(result):
                    return driver     

        except AuthError as e:
            print(f"Auth failed: {e}")
        except ServiceUnavailable as e:
            print(f"Service unavailable: {e}")
        except ClientError as e:
            print(f"Client error (db may not exist): {e}")
        except Exception as e:
            print(f"Unexpected error: {type(e).__name__}: {e}")  