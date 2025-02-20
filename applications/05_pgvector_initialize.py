import json

import pandas as pd
import psycopg2
import numpy as np
from tqdm import tqdm
from vertexai.language_models import TextEmbeddingInput, TextEmbeddingModel

#Docker command
# docker run -e POSTGRES_USER=myuser \
#            -e POSTGRES_PASSWORD=mypassword \
#            -e POSTGRES_DB=pgvectordb \
#            --name pgvector \
#            -p 5483:5432 \
#            -d ankane/pgvector


# Load Google Cloud embedding model
embedding_model = TextEmbeddingModel.from_pretrained("text-embedding-005")
task = "RETRIEVAL_DOCUMENT"
conn = psycopg2.connect(
        dbname="pgvectordb",
        user="myuser",
        password="mypassword",
        port=5483,
        host="localhost"
    )

# Connect to PostgreSQL
def get_pg_connection():
    return conn

def initialize_vectordb(conn):
    # Create a table with a vector column
    with open("resources/initialize_vector_db.sql", "r") as file:
        sql_query = file.read()

    with conn.cursor() as cur:
        cur.execute(sql_query)
        conn.commit()

def insert_skill_record(conn, skill_info):
    """Inserts a single record into the database."""
    with conn.cursor() as cur:
        embedding = np.array(skill_info['embedding']).tolist()
        cur.execute("""
            INSERT INTO skills (skill_id, canonical_id, skill_name, skill_description, embedding)
            VALUES (%s, %s, %s, %s, %s)
        """, (
            skill_info['skill_id'],
            skill_info['canonical_id'],
            skill_info['skill_name'],
            skill_info['skill_description'],
            embedding
        ))
        conn.commit()


def insert_role_record(conn, role_info):
    """Inserts a single record into the database."""
    with conn.cursor() as cur:
        embedding = np.array(role_info['embedding']).tolist()
        cur.execute("""
            INSERT INTO role (role_id, role_name, role_description, embedding)
            VALUES (%s, %s, %s, %s)
        """, (
            role_info['role_id'],
            role_info['role_name'],
            role_info['role_description'],
            embedding
        ))
        conn.commit()

# Load and process JSON data
def load_skill_json_to_db(skill_df):
    """Reads a JSON file and inserts data into PostgreSQL with embeddings."""
    conn = get_pg_connection()

    embeddings = embedding_model.get_embeddings([TextEmbeddingInput(text, task) for text in skill_df['skill_description']])
    skill_df.loc[:, "embedding"] = [embedding.values for embedding in embeddings]

    for skill_info in skill_df.to_dict(orient="records"):
        insert_skill_record(conn, skill_info)


# Load and process JSON data
def load_role_json_to_db(role_df):
    """Reads a JSON file and inserts data into PostgreSQL with embeddings."""
    conn = get_pg_connection()

    embeddings = embedding_model.get_embeddings([TextEmbeddingInput(text, task) for text in role_df['role_description']])
    role_df.loc[:, "embedding"] = [embedding.values for embedding in embeddings]

    for role_info in role_df.to_dict(orient="records"):
        insert_role_record(conn, role_info)


if __name__ == "__main__":
    conn = get_pg_connection()
    initialize_vectordb(conn)
    with open("templates/skill_list.json", "r", encoding="utf-8") as file:
        skill_list = json.load(file)  # Load JSON file
    skill_df = pd.DataFrame(skill_list)

    with open("templates/role_list.json", "r", encoding="utf-8") as file:
        role_list = json.load(file)  # Load JSON file
    role_df = pd.DataFrame(role_list)

    chunk_size = 10
    for start in tqdm(range(0, len(role_df), chunk_size)):
        chunk = role_df.iloc[start:start + chunk_size]
        load_role_json_to_db(chunk)

    chunk_size = 20
    for start in tqdm(range(0, len(skill_df), chunk_size)):
        chunk = skill_df.iloc[start:start + chunk_size]
        load_skill_json_to_db(chunk)

    conn.close()