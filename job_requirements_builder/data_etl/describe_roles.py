import json
import pandas as pd
from sqlalchemy import create_engine, text
import os
import logging

from job_requirements_builder.settings import ROLES_LIST_PATH
from job_requirements_builder.utils import upload_to_gcp, retry_with_backoff

from google import genai
from google.genai.types import HttpOptions
from tqdm import tqdm
import google.genai.errors as genai_errors


class RoleDescriber:
    def __init__(self):
        self.base_dir = os.path.dirname(__file__)

        self.DB_USER = os.getenv("JOBS_DB_USER")
        self.DB_PWD = os.getenv("JOBS_DB_PWD")
        self.DB_HOST = os.getenv("JOBS_DB_HOST")
        self.DB_PORT = os.getenv("JOBS_DB_PORT")
        self.DB_NAME = os.getenv("JOBS_DB_NAME")
        self.DB_URL = f"postgresql://{self.DB_USER}:{self.DB_PWD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
        print(self.DB_URL)
        try:
            self.engine = create_engine(
                self.DB_URL,
                pool_size=20,
                max_overflow=0,
                pool_recycle=200,
                pool_pre_ping=True,
            )
        except Exception as e:
            logging.error(f"Error creating engine: {e}")
            raise e
        self.llm = genai.Client(http_options=HttpOptions(api_version="v1"))

    def load_role_list(self):
        try:
            role_sql_path = os.path.join(
                self.base_dir, "..", "resources", "valid_roles.sql"
            )
            with open(role_sql_path, "r") as file:
                sql_query = text(file.read())
            with self.engine.connect() as connection:
                result = connection.execute(sql_query)
                df = pd.DataFrame(result.fetchall(), columns=result.keys())
        except Exception as e:
            logging.error("Error loading role list: {}".format(e))
            raise e
        return df

    @retry_with_backoff(max_retries=5, exceptions=(genai_errors.ServerError,))
    def build_role_description(self, role_name):
        prompt = f"""
        You are a experienced talent acquisition specialist who has a lot of tacit knowledge about roles. Write a description of the following roles that includes what is their function in a company, responsibilities, which technology they often use, and the difference between Junior, Mid-level, Senior and Principal working as this role.

        The role that you must describe is: {role_name}.
        """
        response = self.llm.models.generate_content(
            model="gemini-1.5-flash", contents=[prompt]
        )
        return response.text

    def process_roles(self):
        logging.info("Processing roles")
        try:
            role_df = self.load_role_list()
            role_list_path = os.path.join(
                self.base_dir, "templates", "role_list.json"
            )
            role_list = (
                json.load(open(role_list_path, "r"))
                if os.path.exists(role_list_path)
                else []
            )
            for role_id, role_name in tqdm(
                role_df.to_numpy(), desc="Processing roles"
            ):
                if role_name in [role["role_name"] for role in role_list]:
                    continue
                role_description = self.build_role_description(role_name)
                role_list.append(
                    {
                        "role_id": role_id,
                        "role_name": role_name,
                        "role_description": role_description,
                    }
                )
                with open(role_list_path, "w") as json_file:
                    json.dump(role_list, json_file, indent=4)
            upload_to_gcp(role_list_path, ROLES_LIST_PATH)
        except Exception as e:
            logging.error("Error processing roles")
            raise e
        print("Role list JSON file created successfully!")


if __name__ == "__main__":
    describer = RoleDescriber()
    describer.process_roles()
