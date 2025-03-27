import os
import pandas as pd
import numpy as np
from tqdm import tqdm
from vertexai.language_models import TextEmbeddingInput, TextEmbeddingModel
from google.api_core.exceptions import InvalidArgument
import logging
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from job_requirements_builder.settings import SKILLS_LIST_PATH, ROLES_LIST_PATH
from job_requirements_builder.utils import load_json_from_gcs


class PGVectorInitializer:
    def __init__(self, gcs_skill_list_key, gcs_role_list_key):
        self.base_dir = os.path.dirname(__file__)
        self.gcs_skill_list_key = gcs_skill_list_key
        self.gcs_role_list_key = gcs_role_list_key
        self.embedding_model = TextEmbeddingModel.from_pretrained("text-embedding-005")
        self.task = "RETRIEVAL_DOCUMENT"

        # Create SQLAlchemy engine
        self.engine = create_engine(
            f"postgresql://"
            f"{os.environ.get('JOB_REQ_BUILDER_DATABASE_USER', 'myuser')}:"
            f"{os.environ.get('JOB_REQ_BUILDER_DATABASE_PWD', 'mypassword')}@"
            f"{os.environ.get('JOB_REQ_BUILDER_DATABASE_HOST', 'localhost')}:"
            f"{os.environ.get('JOB_REQ_BUILDER_DATABASE_PORT', 5483)}/"
            f"{os.environ.get('JOB_REQ_BUILDER_DATABASE_NAME', 'pgvectordb')}",
            pool_size=20,
            max_overflow=0,
            pool_recycle=200,
            pool_pre_ping=True
        )
        self.Session = sessionmaker(bind=self.engine)

    def initialize_vectordb(self):
        logging.info('Loading resources/initialize_vector_db.sql')
        try:
            sql_file_path = os.path.join(self.base_dir, '..', 'resources', 'initialize_vector_db.sql')
            with open(sql_file_path, "r") as file:
                sql_query = file.read()
        except Exception as e:
            logging.error(f'Error loading initialize_vector_db.sql: {e}')
            raise
        try:
            with self.Session() as session:
                session.execute(text(sql_query))
                session.commit()
        except Exception as e:
            logging.error(f'Error initializing vector db queries: {e}')
            raise

    def insert_skill_record(self, skill_info):
        embedding = np.array(skill_info['embedding']).tolist()
        with self.Session() as session:
            session.execute(
                text("""
                    INSERT INTO skills (skill_id, canonical_id, skill_name, skill_description, recommendable_talent_count, embedding)
                    VALUES (:skill_id, :canonical_id, :skill_name, :skill_description, :recommendable_talent_count, :embedding)
                """),
                {
                    "skill_id": skill_info['skill_id'],
                    "canonical_id": skill_info['canonical_id'],
                    "skill_name": skill_info['skill_name'],
                    "skill_description": skill_info['skill_description'],
                    "recommendable_talent_count": skill_info['recommendable_talent_count'],
                    "embedding": str(embedding)  # Convert to string for vector type
                }
            )
            session.commit()

    def insert_role_record(self, role_info):
        embedding = np.array(role_info['embedding']).tolist()
        with self.Session() as session:
            session.execute(
                text("""
                    INSERT INTO role (role_id, role_name, role_description, embedding)
                    VALUES (:role_id, :role_name, :role_description, :embedding)
                """),
                {
                    "role_id": role_info['role_id'],
                    "role_name": role_info['role_name'],
                    "role_description": role_info['role_description'],
                    "embedding": str(embedding)  # Convert to string for vector type
                }
            )
            session.commit()

    def load_skill_json_to_db(self, skill_df):
        logging.info('Loading skill json to db')
        try:
            embeddings = self.embedding_model.get_embeddings(
                [TextEmbeddingInput(text, self.task) for text in skill_df['skill_description']])
            skill_df.loc[:, "embedding"] = [embedding.values for embedding in embeddings]
            for skill_info in skill_df.to_dict(orient="records"):
                self.insert_skill_record(skill_info)
        except InvalidArgument as e:
            logging.error(f"InvalidArgument error: {e}")

    def load_role_json_to_db(self, role_df):
        logging.info('Loading role json to db')
        embeddings = self.embedding_model.get_embeddings(
            [TextEmbeddingInput(text, self.task) for text in role_df['role_description']])
        role_df.loc[:, "embedding"] = [embedding.values for embedding in embeddings]
        for role_info in role_df.to_dict(orient="records"):
            self.insert_role_record(role_info)

    def run(self):
        logging.info('Initializing Vector Database')
        self.initialize_vectordb()
        skill_list = load_json_from_gcs(self.gcs_skill_list_key)
        role_list = load_json_from_gcs(self.gcs_role_list_key)

        if skill_list is not None:
            skill_df = pd.DataFrame(skill_list)
            chunk_size = 20
            for start in tqdm(range(0, len(skill_df), chunk_size)):
                chunk = skill_df.iloc[start:start + chunk_size]
                self.load_skill_json_to_db(chunk)
        else:
            logging.error('Skill list not found')

        if role_list is not None:
            role_df = pd.DataFrame(role_list)
            chunk_size = 10
            for start in tqdm(range(0, len(role_df), chunk_size)):
                chunk = role_df.iloc[start:start + chunk_size]
                self.load_role_json_to_db(chunk)
        else:
            logging.error('Role list not found')
        logging.info('Vector Database initialized successfully!')

    def __del__(self):
        """Cleanup method to ensure engine is disposed"""
        self.engine.dispose()


if __name__ == "__main__":
    initializer = PGVectorInitializer(
        gcs_skill_list_key=SKILLS_LIST_PATH,
        gcs_role_list_key=ROLES_LIST_PATH
    )
    initializer.run()