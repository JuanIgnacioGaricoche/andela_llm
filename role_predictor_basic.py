from google.cloud import bigquery

from langchain_google_vertexai import ChatVertexAI

def query_bigquery_db(query):
    client = bigquery.Client()
    query_job = client.query(query)
    return query_job
    return df

talent_descriptions = query_bigquery_db(query = """
SELECT a.talent_id, a.about
FROM `andela-data-lake.andela_talent_platform_public.myandela_talent` a
WHERE 1=1
  AND a.talent_id = '00999fcb-cde6-45d7-9197-43b3f0a2c9be'
"""
)

for i in talent_descriptions:
    talent_description = i[1]
    

_CHAT_LLM = ChatVertexAI(model="gemini-2.0-flash", temperature=0)
prompt = """Hey! Tell me a joke about cats."""
result = _CHAT_LLM.invoke(prompt)

print(result)