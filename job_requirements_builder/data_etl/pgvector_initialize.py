import os
import json
import pandas as pd
import psycopg2
import numpy as np
from tqdm import tqdm
from vertexai.language_models import TextEmbeddingInput, TextEmbeddingModel
from google.cloud import storage
from google.auth.exceptions import DefaultCredentialsError
from google.api_core.exceptions import InvalidArgument
import logging
from job_requirements_builder.settings import BUCKET_NAME, SKILLS_LIST_PATH, ROLES_LIST_PATH


class PGVectorInitializer:
    def __init__(self, gcs_bucket_name, gcs_skill_list_key, gcs_role_list_key):
        self.gcs_bucket_name = gcs_bucket_name
        self.gcs_skill_list_key = gcs_skill_list_key
        self.gcs_role_list_key = gcs_role_list_key
        self.embedding_model = TextEmbeddingModel.from_pretrained("text-embedding-005")
        self.task = "RETRIEVAL_DOCUMENT"
        self.conn = psycopg2.connect(
            dbname=os.environ.get('PG_DB_NAME', 'pgvectordb'),
            user=os.environ.get('PG_DB_USER', 'myuser'),
            password=os.environ.get('PG_DB_PWD', 'mypassword'),
            port=os.environ.get('PG_DB_PORT', 5483),
            host=os.environ.get('PG_DB_HOST', 'localhost')
        )

        self.gcs_client = storage.Client()

    def get_pg_connection(self):
        return self.conn

    def initialize_vectordb(self):
        with open("../resources/initialize_vector_db.sql", "r") as file:
            sql_query = file.read()
        with self.conn.cursor() as cur:
            cur.execute(sql_query)
            self.conn.commit()

    def insert_skill_record(self, skill_info):
        with self.conn.cursor() as cur:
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
            self.conn.commit()

    def insert_role_record(self, role_info):
        with self.conn.cursor() as cur:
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
            self.conn.commit()

    def load_json_from_gcs(self, key):
        try:
            bucket = self.gcs_client.bucket(self.gcs_bucket_name)
            blob = bucket.blob(key)
            data = blob.download_as_string()
            return json.loads(data)
        except DefaultCredentialsError:
            print("Credentials not available")
            return None

    def load_skill_json_to_db(self, skill_df):
        try:
            embeddings = self.embedding_model.get_embeddings(
                [TextEmbeddingInput(text, self.task) for text in skill_df['skill_description']])
            skill_df.loc[:, "embedding"] = [embedding.values for embedding in embeddings]
            for skill_info in skill_df.to_dict(orient="records"):
                self.insert_skill_record(skill_info)
        except InvalidArgument as e:
            logging.error(f"InvalidArgument error: {e}")

    def load_role_json_to_db(self, role_df):
        embeddings = self.embedding_model.get_embeddings([TextEmbeddingInput(text, self.task) for text in role_df['role_description']])
        role_df.loc[:, "embedding"] = [embedding.values for embedding in embeddings]
        for role_info in role_df.to_dict(orient="records"):
            self.insert_role_record(role_info)

    def run(self):
        self.initialize_vectordb()
        skill_list = self.load_json_from_gcs(self.gcs_skill_list_key)
        role_list = self.load_json_from_gcs(self.gcs_role_list_key)
        if skill_list is not None:
            skill_df = pd.DataFrame(skill_list)
            chunk_size = 20
            for start in tqdm(range(0, len(skill_df), chunk_size)):
                chunk = skill_df.iloc[start:start + chunk_size]
                self.load_skill_json_to_db(chunk)
        if role_list is not None:
            role_df = pd.DataFrame(role_list)
            chunk_size = 10
            for start in tqdm(range(0, len(role_df), chunk_size)):
                chunk = role_df.iloc[start:start + chunk_size]
                self.load_role_json_to_db(chunk)
        self.conn.close()

if __name__ == "__main__":
    initializer = PGVectorInitializer(
        gcs_bucket_name=BUCKET_NAME,
        gcs_skill_list_key=SKILLS_LIST_PATH,
        gcs_role_list_key=ROLES_LIST_PATH
    )
    initializer.run()