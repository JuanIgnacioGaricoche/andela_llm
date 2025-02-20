import json

import psycopg2
import numpy as np
from vertexai.language_models import TextEmbeddingInput, TextEmbeddingModel
from job_payload import JobPayload
from langchain_google_vertexai import ChatVertexAI


embedding_model = TextEmbeddingModel.from_pretrained("text-embedding-005")
task = "RETRIEVAL_DOCUMENT"
conn = psycopg2.connect(
        dbname="pgvectordb",
        user="myuser",
        password="mypassword",
        port=5483,
        host="localhost"
    )

def load_client_info():
    with open('applications/templates/job_description_templates.json', 'r') as file:
        client_jd_templates = json.load(file)
    with open('applications/templates/client_skills.json', 'r') as file:
        client_skills = json.load(file)
    return client_jd_templates, client_skills

def search_similar_skills(query_embedding, top_k=15):
    with conn.cursor() as cur:
        # Convert the query embedding to a PostgreSQL-compatible format (ARRAY)
        embedding = np.array(query_embedding).tolist()

        # Perform the similarity search using cosine distance
        cur.execute("""
            SELECT skill_name, canonical_id
            FROM skills
            ORDER BY embedding <=> %s::vector
            LIMIT %s;
        """, (embedding, top_k))

        results = cur.fetchall()
        return results

def search_similar_roles(query_embedding, top_k=5):
    with conn.cursor() as cur:
        # Convert the query embedding to a PostgreSQL-compatible format (ARRAY)
        embedding = np.array(query_embedding).tolist()

        # Perform the similarity search using cosine distance
        cur.execute("""
            SELECT role_id, role_name
            FROM role
            ORDER BY embedding <=> %s::vector
            LIMIT %s;
        """, (embedding, top_k))

        results = cur.fetchall()
        return results

def enrich_llm_prompt(question, role_results, skill_results, client_skills, client_template):
    """Enrich the LLM prompt with additional information"""
    with open('applications/resources/job_builder_prompt.txt', 'r') as file:
        prompt = file.read()

    prompt = prompt.format(
        question=question,
        recommended_skills="\n".join([f"Skill Name: {skill[0]}, Canonical ID {skill[1]}" for skill in skill_results]),
        recommended_roles="\n".join([f"Role: {role[1]}, Role ID: {role[0]}" for role in role_results]),
        job_description_template=client_template,
        job_skill_frequency=client_skills)
    return prompt

def create_job_post_information(question, client):
    """Return a dictionary with default job post structure and values"""
    query_embedding = embedding_model.get_embeddings([TextEmbeddingInput(question, task)])[0].values
    skill_results = search_similar_skills(query_embedding)
    role_results = search_similar_roles(query_embedding)

    all_client_jd_templates, all_client_skills = load_client_info()
    client_template = all_client_jd_templates[client]
    client_skills = all_client_skills[client]
    client_skills = {role: values for role, values in client_skills.items() if role in [r[1] for r in role_results[:5]]}

    prompt = enrich_llm_prompt(question, role_results, skill_results, client_skills, client_template)

    llm = ChatVertexAI(model="gemini-1.5-flash", temperature=0)
    structured_llm = llm.with_structured_output(JobPayload)
    job_data = structured_llm.invoke(prompt)
    if job_data is None:
        return {"status": 422, "message": "Failed to retrieve data from VertexAI."}, [], [], {}, ""
    return job_data.model_dump(), skill_results, role_results, client_skills, client_template

if __name__ == "__main__":
    job_description = "I want a data scientist with some experience using LLMs, langchain, PyTorch, etc."
    client = "GitHub"
    job_data = create_job_post_information(job_description, client)
    print(job_data)