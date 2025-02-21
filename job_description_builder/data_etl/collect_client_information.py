import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
from google.cloud import storage

import os
import json
import logging

class ClientInformationCollector:
    def __init__(self):
        # Load environment variables
        load_dotenv()

        # Database connection parameters from .env
        self.DB_USER = os.getenv("JOBS_DB_USER")
        self.DB_PWD = os.getenv("JOBS_DB_PWD")
        self.DB_HOST = os.getenv("JOBS_DB_HOST")
        self.DB_PORT = os.getenv("JOBS_DB_PORT")
        self.DB_NAME = os.getenv("JOBS_DB_NAME")

        self.DB_URL = f"postgresql://{self.DB_USER}:{self.DB_PWD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"

        # Create an engine and connect to the database
        self.engine = create_engine(self.DB_URL)
        self.bucket_name = os.getenv("andela-data-science-playground/talent_search_experience/")


    def upload_to_gcp(self, source_file_name, destination_blob_name):
        """Uploads a file to the GCP bucket."""
        try:
            storage_client = storage.Client()
            bucket = storage_client.bucket(self.bucket_name)
            blob = bucket.blob(destination_blob_name)
            blob.upload_from_filename(source_file_name)
            logging.info(f"File {source_file_name} uploaded to {destination_blob_name}.")
        except Exception as e:
            logging.error(f"Error uploading file to GCP: {e}")

    def build_skill_per_client(self):
        # Read SQL query from file
        try:
            with open("resources/client_skill_count.sql", "r") as file:
                sql_query = text(file.read())

            # Execute the query and load data into a Pandas DataFrame
            with self.engine.connect() as connection:
                result = connection.execute(sql_query)
                df = pd.DataFrame(result.fetchall(), columns=result.keys())

            df['frequency'] = (df.jobs_with_skill / df.total_jobs).astype(float)

            # Group by company_name and role_name, then sort and select top 5 skills
            grouped = df.groupby(['company_name', 'role_name']).apply(
                lambda x: x.nlargest(5, 'frequency')[['skill_name', 'frequency']].to_dict(orient='records')
            ).reset_index()

            # Convert the grouped DataFrame to a nested dictionary
            client_skills = grouped.groupby('company_name').apply(
                lambda x: dict(zip(x['role_name'], x[0]))
            ).to_dict()

            json_file_path = "templates/client_skills.json"
            with open(json_file_path, "w") as json_file:
                json.dump(client_skills, json_file, indent=4)

            self.upload_to_gcp(json_file_path, "client_skills.json")

        except Exception as e:
            logging.error(f"Error on building skills per client: {e}")

        logging.info("Client skills JSON file created successfully!")

    def build_job_description_template(self):
        # Read SQL query from file
        with open("resources/job_descriptions.sql", "r") as file:
            sql_query = text(file.read())

        try:
            # Execute the query and load data into a Pandas DataFrame
            with self.engine.connect() as connection:
                result = connection.execute(sql_query)
                df = pd.DataFrame(result.fetchall(), columns=result.keys())

            # Convert the DataFrame to a dictionary
            job_description_by_client = df.groupby('company_name')['description'].apply(list).to_dict()

            json_file_path = "templates/job_description_by_client.json"
            with open(json_file_path, "w") as json_file:
                json.dump(job_description_by_client, json_file, indent=4)

            self.upload_to_gcp(json_file_path, "job_description_by_client.json")

        except Exception as e:
            logging.error(f"Error on building job description template per client: {e}")
        logging.info("Job description template JSON file created successfully!")

if __name__ == "__main__":
    collector = ClientInformationCollector()
    collector.build_skill_per_client()
    collector.build_job_description_template()
