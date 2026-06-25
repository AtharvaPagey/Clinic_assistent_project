from langchain_chroma import Chroma
from langchain_google_genai import GoogleGenerativeAIEmbeddings, ChatGoogleGenerativeAI
from langchain_ollama import OllamaLLM, OllamaEmbeddings
import concurrent.futures
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
import json
import argparse
import time
import sys

load_dotenv()


def single_disease_process(disease, symptoms, info, retriver, model):
    query = f"What are the causes, symptoms, and diagnosis of {disease}?"

    retrieved_info = retriver.invoke(query)

    if not retrieved_info:
        return {
            "disease": disease,
            "definition": "No clinical information found for this disease.",
            "score": info['score'],
            "symptomsMatched": info['symptomsMatched']
        }

    docs_text = "\n".join([f"- {doc.page_content[:300]}" for doc in retrieved_info])

    combined_input = f"""Using only the provided clinical documents, respond with a valid JSON object using exactly these keys:
                        {{
                            "definition": "One sentence explaining what {disease} is in simple terms.",
                            "logic": "Brief explanation of why these symptoms ({", ".join(symptoms)}) point to {disease}.",
                            "risks": "Any risk factors relevant to these symptoms.",
                            "doctor_advice": "When to see a doctor.",
                            "recommendations": ["Short recommendation 1", "Short recommendation 2"]
                        }}
                        
                        Documents:
                        {docs_text}
                        
                        Return ONLY the JSON object, nothing else."""

    messages = [
        SystemMessage(
            content="""You are a clinical decision support assistant. 
        Always base your explanation strictly on the provided documents.
        You must output ONLY valid JSON."""
        ),
        HumanMessage(content=combined_input),
    ]

    result_text = model.invoke(messages)
    
    try:
        clean_text = result_text.replace("```json", "").replace("```", "").strip()
        parsed_data = json.loads(clean_text)
    except:
        parsed_data = {"definition": result_text}

    return {
        "disease": disease, 
        "score": info.get('score', 0),
        "symptomsMatched": info.get('symptomsMatched', 0),
        "findingsMatched": info.get('findingsMatched', 0),
        "definition": parsed_data.get("definition", ""),
        "logic": parsed_data.get("logic", ""),
        "risks": parsed_data.get("risks", ""),
        "doctor_advice": parsed_data.get("doctor_advice", ""),
        "recommendations": parsed_data.get("recommendations", [])
    }


def retriver(diseases, symptoms):
    # embed_model = GoogleGenerativeAIEmbeddings(
    #     model="models/gemini-embedding-001",
    #     task_type="retrieval_query"
    # )

    # model = ChatGoogleGenerativeAI(model = "gemini-2.0-flash")

    storage_directory = "data/chroma_db"

    embed_model = OllamaEmbeddings(model="mxbai-embed-large")

    db = Chroma(
        persist_directory=storage_directory,
        embedding_function=embed_model,
        collection_metadata={"hnsw:space": "cosine"},
    )

    retriver = db.as_retriever(search_kwargs={"k": 3})

    model = OllamaLLM(model="llama3.2", num_predict=300)

    disease_results = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        futures = {
            executor.submit(
                single_disease_process, disease, symptoms, info, retriver, model
            ): disease
            for disease, info in diseases.items()
        }

        for future in concurrent.futures.as_completed(futures):
            try:
                result = future.result()
                disease_results.append(result)
            except Exception as exc:
                disease = futures[future]
                print(
                    f"ERROR: Disease {disease} generated an exception: {exc}",
                    file=sys.stderr,
                )

    return disease_results


if __name__ == "__main__":

    parser = argparse.ArgumentParser()
    parser.add_argument("--diseases", type=str)
    parser.add_argument("--symptoms", type=str)
    arg = parser.parse_args()

    diseases = json.loads(arg.diseases)
    symptoms = json.loads(arg.symptoms)

    print("DEBUG diseases:", diseases, file=sys.stderr)
    print("DEBUG type:", type(diseases), file=sys.stderr)

    diseaseres = retriver(diseases=diseases, symptoms=symptoms)

    print(json.dumps(diseaseres))
