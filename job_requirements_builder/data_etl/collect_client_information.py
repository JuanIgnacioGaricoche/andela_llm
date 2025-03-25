import os
import json
import logging
import re

import pandas as pd
from sqlalchemy import create_engine, text
from job_requirements_builder.settings import (
    CLIENT_JOB_DESCRIPTION_PATH,
    CLIENT_SKILL_PATH,
)
from job_requirements_builder.utils import upload_to_gcp


class ClientInformationCollector:
    def __init__(self):
        # Load environment variables
        self.base_dir = os.path.dirname(__file__)
        self.DB_USER = os.getenv("JOBS_DB_USER")
        self.DB_PWD = os.getenv("JOBS_DB_PWD")
        self.DB_HOST = os.getenv("JOBS_DB_HOST")
        self.DB_PORT = os.getenv("JOBS_DB_PORT")
        self.DB_NAME = os.getenv("JOBS_DB_NAME")
        self.DB_URL = f"postgresql://{self.DB_USER}:{self.DB_PWD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
        # Create an engine and connect to the database
        self.engine = create_engine(
            self.DB_URL,
            pool_size=20,
            max_overflow=0,
            pool_recycle=200,
            pool_pre_ping=True,
        )

    def clean_html_tags_and_links(self, text):
        # Remove HTML tags
        clean_text = re.sub(r"<[^>]+>", "", text)
        # Remove URLs (http/https links)
        clean_text = re.sub(r"https?://\S+", "", clean_text)
        # Remove markdown-style links [text](url)
        clean_text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", clean_text)
        return clean_text

    def build_skill_per_client(self):
        # Read SQL query from file
        logging.info("Collection client skills information")
        try:
            sql_file_path = os.path.join(
                self.base_dir, "..", "resources", "client_skill_count.sql"
            )
            with open(sql_file_path, "r") as file:
                sql_query = text(file.read())

            # Execute the query and load data into a Pandas DataFrame
            with self.engine.connect() as connection:
                result = connection.execute(sql_query)
                df = pd.DataFrame(result.fetchall(), columns=result.keys())

            df["frequency"] = (df.jobs_with_skill / df.total_jobs).astype(float)

            # Group by client_id and role_name, then sort and select top 5 skills
            grouped = (
                df.groupby(["client_id", "client_name", "role_name"])
                .apply(
                    lambda x: x.nlargest(5, "frequency")[
                        ["skill_name", "frequency"]
                    ].to_dict(orient="records")
                )
                .reset_index()
            )

            # Convert the grouped DataFrame to a nested dictionary
            client_skills = (
                grouped.groupby("client_id")
                .apply(
                    lambda x: {
                        "client_name": x["client_name"].iloc[0],
                        "skill_roles": dict(zip(x["role_name"], x[0])),
                    }
                )
                .to_dict()
            )

            json_file_path = os.path.join(
                self.base_dir, "templates", "client_skills.json"
            )
            with open(json_file_path, "w") as json_file:
                json.dump(client_skills, json_file, indent=4)

            upload_to_gcp(json_file_path, CLIENT_SKILL_PATH)

        except Exception as e:
            logging.error(f"Error on building skills per client: {e}")

        logging.info("Client skills JSON file created successfully!")

    def build_job_description_template(self):
        # Read SQL query from file
        logging.info("Collection client job descriptions information")

        sql_file_path = os.path.join(
            self.base_dir, "..", "resources", "job_descriptions.sql"
        )
        with open(sql_file_path, "r") as file:
            sql_query = text(file.read())

        try:
            # Execute the query and load data into a Pandas DataFrame
            with self.engine.connect() as connection:
                result = connection.execute(sql_query)
                df = pd.DataFrame(result.fetchall(), columns=result.keys())

            # Convert the DataFrame to a dictionary
            job_description_by_client = (
                df.groupby("client_id")
                .apply(
                    lambda x: {
                        "client_name": x["client_name"].iloc[0],
                        "descriptions": [
                            self.clean_html_tags_and_links(desc)
                            for desc in x["description"].tolist()
                        ],
                    }
                )
                .to_dict()
            )

            json_file_path = os.path.join(
                self.base_dir, "templates", "job_description_by_client.json"
            )
            with open(json_file_path, "w") as json_file:
                json.dump(job_description_by_client, json_file, indent=4)

            upload_to_gcp(json_file_path, CLIENT_JOB_DESCRIPTION_PATH)

        except Exception as e:
            logging.error(
                f"Error on building job description template per client: {e}"
            )
        logging.info("Job description template JSON file created successfully!")


if __name__ == "__main__":
    collector = ClientInformationCollector()
    collector.build_skill_per_client()
    collector.build_job_description_template()
