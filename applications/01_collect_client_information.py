import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
import os
import json

# Load environment variables
load_dotenv()

# Database connection parameters from .env
DB_USER = os.getenv("JOBS_DB_USER")
DB_PWD = os.getenv("JOBS_DB_PWD")
DB_HOST = os.getenv("JOBS_DB_HOST")
DB_PORT = os.getenv("JOBS_DB_PORT")
DB_NAME = os.getenv("JOBS_DB_NAME")

DB_URL = f"postgresql://{DB_USER}:{DB_PWD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

# Create an engine and connect to the database
engine = create_engine(DB_URL)


def build_skill_per_client():
    # Read SQL query from file
    with open("resources/client_skill_count.sql", "r") as file:
        sql_query = text(file.read())

    # Execute the query and load data into a Pandas DataFrame
    with engine.connect() as connection:
        result = connection.execute(sql_query)
        df = pd.DataFrame(result.fetchall(), columns=result.keys())

    df[ 'frequency'] = (df.jobs_with_skill / df.total_jobs).astype(float)

    # Group by company_name and role_name, then sort and select top 5 skills
    grouped = df.groupby(['company_name', 'role_name']).apply(
        lambda x: x.nlargest(5, 'frequency')[['skill_name', 'frequency']].to_dict(orient='records')
    ).reset_index()

    # Convert the grouped DataFrame to a nested dictionary
    client_skills = grouped.groupby('company_name').apply(
        lambda x: dict(zip(x['role_name'], x[0]))
    ).to_dict()

    with open("templates/client_skills.json", "w") as json_file:
        json.dump(client_skills, json_file, indent=4)

    print("Client skills JSON file created successfully!")

def build_job_description_template():
    # Read SQL query from file
    with open("resources/job_descriptions.sql", "r") as file:
        sql_query = text(file.read())

    # Execute the query and load data into a Pandas DataFrame
    with engine.connect() as connection:
        result = connection.execute(sql_query)
        df = pd.DataFrame(result.fetchall(), columns=result.keys())

    # Convert the DataFrame to a dictionary
    job_description_by_client = df.groupby('company_name')['description'].apply(list).to_dict()

    with open("templates/job_description_by_client.json", "w") as json_file:
        json.dump(job_description_by_client, json_file, indent=4)

    print("Job description template JSON file created successfully!")

if __name__ == "__main__":
    # build_skill_per_client()
    build_job_description_template()
