import psycopg2
import os
import numpy as np
import pandas as pd

from google.cloud import bigquery

from vertexai.language_models import TextEmbeddingInput, TextEmbeddingModel
from langchain_google_vertexai import ChatVertexAI
from pydantic import BaseModel, Field

class TalentRole(BaseModel):
    """Model for a talent's role at a company"""
    role_name: str = Field(..., description="The name of the role")
    role_id: str = Field(..., description="The id of the role")

predicted_talent_roles = pd.DataFrame(columns=['talent_id', 'talent_url', 'real_role_name', 'predicted_role_id', 'predicted_role_name'])

embedding_model = TextEmbeddingModel.from_pretrained("text-embedding-005")
task = "RETRIEVAL_DOCUMENT"

_CHAT_LLM = ChatVertexAI(model="gemini-2.0-flash", temperature=0)
structured_llm = _CHAT_LLM.with_structured_output(TalentRole)

experiment = 'llm_work_history'
path_to_output = 'C:/Users/garic/OneDrive/Escritorio/product_analytics/aiml_2483/output/' + experiment + '/predicted_other_roles.csv'

def query_bigquery_db(query):
    client = bigquery.Client()
    query_job = client.query(query)
    return query_job
    return df

talent_descriptions = query_bigquery_db(query = """
WITH
available_other_talent AS
(
SELECT t.talent_id, t.about, r.name AS talent_role
FROM `andela-data-lake.andela_talent_platform_public.myandela_talent` t
  LEFT JOIN `andela-data-lake.andela_talent_platform_public.talent_control_flags` tcf ON t.talent_id = tcf.talent_id
  LEFT JOIN `andela-data-lake.andela_talent_platform_public.myandela_role` r ON t.role_id = r.role_id
WHERE 1=1
  AND (t.disbanded IS NOT TRUE OR t.disbanded IS NULL)
  AND t.certification_status = 'CERTIFIED'
  AND t.match_ready IS TRUE
  AND tcf.test_user IS FALSE
  AND t.country IS NOT NULL
  AND t.salesforce_id IS NOT NULL
),
results AS
(
SELECT a.*
FROM available_other_talent a
WHERE 1=1
  AND a.about IS NOT NULL
  AND a.about NOT IN ('-','','n/a','- .')
  -- AND talent_role NOT IN ('DataOps (ML Ops/AI Ops)','Commerce Cloud Developer','Other')
  AND talent_role = 'Other'
)
SELECT * FROM results ORDER BY RAND() LIMIT 2000
;
"""
)

talent_work_history = query_bigquery_db(query = """
WITH
available_talent AS
(
SELECT t.talent_id
FROM `andela-data-lake.andela_talent_platform_public.myandela_talent` t
  LEFT JOIN `andela-data-lake.andela_talent_platform_public.talent_control_flags` tcf ON t.talent_id = tcf.talent_id
  LEFT JOIN `andela-data-lake.andela_talent_platform_public.myandela_role` r ON t.role_id = r.role_id
WHERE 1=1
  AND (t.disbanded IS NOT TRUE OR t.disbanded IS NULL)
  AND t.certification_status = 'CERTIFIED'
  AND t.match_ready IS TRUE
  AND tcf.test_user IS FALSE
  AND t.country IS NOT NULL
  AND t.salesforce_id IS NOT NULL
)
SELECT
  a.*, mt.job_role, IF(LENGTH(mt.job_accomplishment)<25,NULL,mt.job_accomplishment) AS job_accomplishment, mt.start_date, mt.end_date, mt.current_job AS is_current_job
FROM available_talent a
  LEFT JOIN `andela-data-lake.andela_talent_platform_public.myandela_talentprofessional` mt ON a.talent_id = mt.talent_id
WHERE 1=1
  -- AND mt.job_accomplishment IS NOT NULL
  -- AND mt.job_accomplishment != ''
  -- AND LENGTH(mt.job_accomplishment) > 2
  AND mt.job_role != 'Missing Job Role'
  AND mt.card_dismissed = false
  -- AND mt.talent_id = 'e1c33576-5fb9-4dfe-8df9-3856d0a58474'
QUALIFY ROW_NUMBER() OVER(PARTITION BY a.talent_id ORDER BY mt.start_date DESC)<=2
;
"""
)

df_talent_work_history = talent_work_history.to_dataframe()

conn = psycopg2.connect(
        dbname="pgvectordb",
        user="myuser",
        password="mypassword",
        port=5483,
        host="localhost"
    )

def search_similar_roles(query_embedding, top_k=15):
    with conn.cursor() as cur:
        # Convert the query embedding to a PostgreSQL-compatible format (ARRAY)
        embedding = np.array(query_embedding).tolist()

        # Perform the similarity search using cosine distance
        cur.execute("""
            SELECT role_id, role_name
            FROM role
            WHERE role_name NOT IN ('DataOps (ML Ops/AI Ops)','Commerce Cloud Developer','Other')
            ORDER BY embedding <#> %s::vector
            LIMIT %s;
        """, (embedding, top_k))

        columns = [desc[0] for desc in cur.description]
        results = cur.fetchall()
        return results, columns

if __name__ == "__main__":
    for index, row in enumerate(talent_descriptions, start=1):
        talent_description = row['about']
        talent_id = row['talent_id']
        talent_role = row['talent_role']
        
        talent_work_histories = df_talent_work_history[df_talent_work_history['talent_id']==talent_id].drop(columns=['talent_id'])
        talent_work_histories.to_json(orient='records', lines=False)

        query_embedding = embedding_model.get_embeddings([TextEmbeddingInput(talent_description, task)])[0].values
        similar_roles, columns = search_similar_roles(query_embedding)

        prompt = """
        You're a bot that only returns a JSON file.
        Here is the talent description: {}
        Here is the talent work history describing the role of the talent in the job, a summary of their accomplishments, the start date, the end date, and a boolean indicating if it's the current job: {}
        Instructions:
        Analyze the talent information (description and work history) and pick which is the role that is most suitable for them. Choose from this list of (role_id, role_name): {}

        Return a JSON file with the role_id and role_name. Remove every other text.
        """.format(talent_description, talent_work_histories, similar_roles)

        result = structured_llm.invoke(prompt)
        predicted_talent_roles.loc[len(predicted_talent_roles)] = [talent_id, "app.andela.com/talent/"+talent_id, talent_role, result.role_id, result.role_name]
        if index % 50 == 0:
            print("Processed talent number "+str(index))

predicted_talent_roles.to_csv(path_to_output)
print("Finish")