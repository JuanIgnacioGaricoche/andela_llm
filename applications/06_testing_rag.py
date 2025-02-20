import json

import pandas as pd
import psycopg2
import numpy as np
from tqdm import tqdm
from vertexai.language_models import TextEmbeddingInput, TextEmbeddingModel

embedding_model = TextEmbeddingModel.from_pretrained("text-embedding-005")
task = "RETRIEVAL_DOCUMENT"
conn = psycopg2.connect(
        dbname="pgvectordb",
        user="myuser",
        password="mypassword",
        port=5483,
        host="localhost"
    )


def search_similar_skills(query_embedding, top_k=15):
    with conn.cursor() as cur:
        # Convert the query embedding to a PostgreSQL-compatible format (ARRAY)
        embedding = np.array(query_embedding).tolist()

        # Perform the similarity search using cosine distance
        cur.execute("""
            SELECT skill_id, skill_name, embedding
            FROM skills
            ORDER BY embedding <=> %s::vector
            LIMIT %s;
        """, (embedding, top_k))

        results = cur.fetchall()
        return results

def search_similar_roles(query_embedding, top_k=15):
    with conn.cursor() as cur:
        # Convert the query embedding to a PostgreSQL-compatible format (ARRAY)
        embedding = np.array(query_embedding).tolist()

        # Perform the similarity search using cosine distance
        cur.execute("""
            SELECT role_id, role_name, embedding
            FROM role
            ORDER BY embedding <=> %s::vector
            LIMIT %s;
        """, (embedding, top_k))

        results = cur.fetchall()
        return results

if __name__ == "__main__":
    job_description = "I want a data scientist with some experience using LLMs, langchain, PyTorch, etc."
    query_embedding = embedding_model.get_embeddings([TextEmbeddingInput(job_description, task)])[0].values
    skill_results = search_similar_skills(query_embedding)
    role_results = search_similar_roles(query_embedding)
    print()
