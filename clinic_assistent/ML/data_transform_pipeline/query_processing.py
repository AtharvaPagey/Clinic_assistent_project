import os
import ML.data_transform_pipeline.db_connection as db_connection
from ML.data_transform_pipeline.exception import error

class processing:
    def __init__(self, symptom_set):
        self.symptom_set = symptom_set
    
    def query_processing(self):
        connector = db_connection.connection

        driver = connector.check_connection()

        disease_set = set()

        for symptom in self.symptom_set:
            query = f"MATCH (s:Symptom)-[:HAS_POSSIBLE_DISEASE]->(d:Disease) WHERE toLower(s.name) CONTAINS toLower({symptom}) RETURN s.name AS symptom, collect(d.name) AS diseases"
            result = driver.run(query)
            # This part of getting result and the way to adding the result elements can change acc to how the driver gives reault
            for record in result:
                diseases = record["diseases"]
                for disease in diseases:
                    disease_set.add(disease)
        
        if not disease_set:
            raise error("No result disease found")
        
        return disease_set


