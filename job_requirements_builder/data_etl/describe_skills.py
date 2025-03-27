import json
import pandas as pd
from sqlalchemy import create_engine, text
import os

from job_requirements_builder.settings import SKILLS_LIST_PATH
from job_requirements_builder.utils import upload_to_gcp, retry_with_backoff

from google import genai
from google.genai.types import HttpOptions
from tqdm import tqdm
import logging

import google.genai.errors as genai_errors

class SkillDescriber:
    def __init__(self):
        self.base_dir = os.path.dirname(__file__)
        self.DB_USER = os.getenv("JOBS_DB_USER")
        self.DB_PWD = os.getenv("JOBS_DB_PWD")
        self.DB_HOST = os.getenv("JOBS_DB_HOST")
        self.DB_PORT = os.getenv("JOBS_DB_PORT")
        self.DB_NAME = os.getenv("JOBS_DB_NAME")
        self.additional_context = json.load(
            open(os.path.join(self.base_dir, 'templates', 'skills_additional_context.json'), "r"))
        self.DB_URL = f"postgresql://{self.DB_USER}:{self.DB_PWD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"

        self.TALENT_DB_USER = os.environ.get("TALENT_DB_USER")
        self.TALENT_DB_PWD = os.environ.get("TALENT_DB_PWD")
        self.TALENT_DB_HOST = os.environ.get("TALENT_DB_HOST")
        self.TALENT_DB_PORT = os.environ.get("TALENT_DB_PORT", "5432")
        self.TALENT_DB_NAME = os.environ.get("TALENT_DB_NAME")
        self.TALENT_DB_URL = f"postgresql://{self.TALENT_DB_USER}:{self.TALENT_DB_PWD}@{self.TALENT_DB_HOST}:{self.TALENT_DB_PORT}/{self.TALENT_DB_NAME}"
        self.engine = create_engine(self.DB_URL)
        self.talent_engine = create_engine(self.TALENT_DB_URL)
    
    def load_skill_list(self):
        try:
            sql_file_path = os.path.join(self.base_dir, '..', 'resources', 'valid_skills.sql')
            with open(sql_file_path, "r") as file:
                sql_query = text(file.read())
            with self.talent_engine.connect() as connection:
                result = connection.execute(sql_query)
                df = pd.DataFrame(result.fetchall(), columns=result.keys())
            return df.loc[df.name.isin(self.additional_context.keys()).values.argsort()[::-1]].reset_index(drop=True)
        except Exception as e:
            logging.error('Error loading skill list {}'.format(e))
            raise

    @retry_with_backoff(max_retries=5, exceptions=(genai_errors.ServerError,))
    def build_skill_description(self, skill_name):
        llm = genai.Client(http_options=HttpOptions(api_version="v1"))
        context = f"Additional Context: {self.additional_context.get(skill_name, '')}" if skill_name in self.additional_context else ""
        prompt = f"""
        You are a experienced talent acquisition specialist who has a lot of tacit knowledge about skills. Write a description of the following skills that includes who uses it, what it is used for, and why it is important.

        The skill that you must describe is: {skill_name}.
        {context}
        """
        response = llm.models.generate_content(
            model="gemini-2.0-flash",
            contents=[
                prompt
            ]
        )
        return response.text

    def run(self):
        logging.info('Processing skills')
        try:
            skill_df = self.load_skill_list()
            skill_list_path = os.path.join(self.base_dir, 'templates', 'skill_list.json')
            skill_list = json.load(open(skill_list_path, "r")) if os.path.exists(skill_list_path) else []
            for skill_id, skill_name, skill_canonical_id, talent_skill_count in tqdm(skill_df.to_numpy(), desc="Processing skills"):
                if skill_name in [skill["skill_name"] for skill in skill_list]:
                    continue
                skill_description = self.build_skill_description(skill_name)
                skill_list.append(
                    {"skill_name": skill_name, "canonical_id": skill_canonical_id,
                     "skill_description": skill_description,
                     "skill_id": str(skill_id),
                     "recommendable_talent_count": talent_skill_count})
                with open(skill_list_path, "w") as json_file:
                    json.dump(skill_list, json_file, indent=4)
            upload_to_gcp(skill_list_path, SKILLS_LIST_PATH)
            logging.info("Skill list JSON file created successfully!")
        except Exception as e:
            logging.error('Error processing skills')


if __name__ == "__main__":
    describer = SkillDescriber()
    describer.run()