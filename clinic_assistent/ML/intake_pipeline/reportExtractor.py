from langchain_ollama import ChatOllama
from langchain_core.messages import SystemMessage, HumanMessage
import re
import json
import traceback


class ReportExtractor:
    def __init__(self, modelName="llama3.2"):
        self.model = ChatOllama(model=modelName, num_predict=300, format="json")

    def res_to_json(self, res_content: str) -> dict:
        """Returns a json valid string as a json object"""
        try:
            pattern = r"```json(.*?)```"
            matches = re.findall(pattern, res_content, re.DOTALL)
            if matches:
                json_str = matches[0].strip()
            else:
                # fallback: assume whole response is JSON
                json_str = res_content.strip()

            json_content = json.loads(json_str)

            return json_content

        except json.JSONDecodeError as e:
            print(f"json parse error: {str(e)}")
            return {"symptoms": [], "findings": []}

        except Exception as e:
            print(f"ERROR: res_to_json failed: {str(e)}")
            traceback.print_exc()
            return {"symptoms": [], "findings": []}

    def extractReportData(self, data: str):
        """Uses LLM based data extraction to extract symptoms, and findings from reports and prescriptions"""
        try:
            prompt = f"""From the report below, extract:
                        1. symptoms: list of symptom strings from chief complaints
                        2. findings: list of individual abnormal test results as plain strings

                        For findings, list EACH abnormal test separately, like:
                        "Hemoglobin is Low at 9.8 g/dL"
                        "Serum Ferritin is Low at 11 ng/mL"

                        Do NOT group by category. Do NOT return nested objects.

                        ---DATA STARTS---
                        {data}
                        ---DATA ENDS---

                        Return ONLY: {{"symptoms": ["..."], "findings": ["..."]}}
                        """
            messages = [
                SystemMessage(
                    content="""You are a clinical decision support assistant.
                              Your role is to extract a set of symptoms and findings from a patient's lab report or previous doctor prescriptions.
                              Always write your response only from the provided data. If there is no explicit mention of the finding or symptom, do not write any
                              text of your own."""
                ),
                HumanMessage(content=prompt),
            ]
            result = self.model.invoke(messages)
            print("RAW LLM OUTPUT:", result.content)
            resJson = self.res_to_json(result.content)

            def flatten(items):
                flat = []
                for item in items:
                    if isinstance(item, dict):
                        text = item.get("name") or item.get("description") or item.get("text") or ""
                        if not text:
                            test = item.get("test", "")
                            result = item.get("result", "")
                            flag = item.get("flag", "")
                            text = f"{test} {flag} {result}".strip()
                        if text:
                            flat.append(text)
                    elif isinstance(item, str) and len(item.strip()) > 2:
                        flat.append(item.strip())
                return flat

            resJson["symptoms"] = flatten(resJson.get("symptoms", []))
            resJson["findings"] = flatten(resJson.get("findings", []))

            print("EXTRACTED:", resJson)
            return resJson
        
        except Exception as e:
            print(f"ERROR: extractReportData failed: {str(e)}")
            traceback.print_exc()
            return {"symptoms": [], "findings": []}


if __name__ == "__main__":
    pass
