import json
import os
import re
import numpy as np
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from vertexai.language_models import TextEmbeddingInput, TextEmbeddingModel
from job_requirements_builder.utils import load_json_from_gcs
from job_requirements_builder.payload_models.job_payload import JobPayload, JobSkillValidatorPayload
from langchain_google_vertexai import ChatVertexAI


class JobRequirementsBuilder:
    def __init__(self, dbname, user, password, port, host):
        
        self.embedding_model = TextEmbeddingModel.from_pretrained("text-embedding-005")
        self.task = "RETRIEVAL_DOCUMENT"
        self.seed = 42
        self.engine = create_engine(
            f"postgresql://{user}:{password}@{host}:{port}/{dbname}",
            pool_size=20,
            max_overflow=0,
            pool_recycle=200,
            pool_pre_ping=True
        )
        self.Session = sessionmaker(bind=self.engine)

        self.all_client_jd_templates, self.all_client_skills = self.load_client_info()
        self.load_prompt()
        self.load_text_replacements()

    def load_text_replacements(self):
        base_dir = os.path.dirname(__file__)
        tech_abbreviations_path = os.path.join(base_dir, 'data_etl', 'templates', 'text_replacements.json')
        with open(tech_abbreviations_path, 'r') as file:
            self.text_replacements = json.load(file)


    def load_prompt(self):
        base_dir = os.path.dirname(__file__)
        prompt_path = os.path.join(base_dir, 'data_etl', 'templates', 'job_builder_prompt.txt')
        with open(prompt_path, 'r') as file:
            self.prompt = file.read()

        skill_validator_prompt_path = os.path.join(base_dir, 'data_etl', 'templates', 'skill_validator_prompt.txt')
        with open(skill_validator_prompt_path, 'r') as file:
            self.skill_validator_prompt = file.read()

    def load_client_info(self):
        client_jd_templates = load_json_from_gcs('job_requirements_builder/templates/job_description_templates.json')
        client_skills = load_json_from_gcs('job_requirements_builder/client_skills.json')
        return client_jd_templates, client_skills

    def validate_skills(self, prompt, skills):
        all_skills = self.get_all_skills()
        skill_validator_prompt = self.skill_validator_prompt.format(question=prompt, recommended_skills=skills, skills_options=all_skills)
        llm = ChatVertexAI(model="gemini-2.0-flash", temperature=0, do_sample=False, max_tokens=8192, top_p=0, seed=self.seed)
        structured_llm = llm.with_structured_output(JobSkillValidatorPayload)
        job_data = structured_llm.invoke(skill_validator_prompt)
        if job_data is None:
            return {"status": 422, "message": "Failed to retrieve data from VertexAI."}, [], [], {}, ""
        job_data = job_data.model_dump()
        all_skill_names = {s[0] for s in all_skills}
        filtered_job_data_skills = [
            skill for skill in job_data['skills']
            if skill['name'] in all_skill_names
        ]

        # Update job_data['skills'] with the filtered list
        job_data['skills'] = filtered_job_data_skills
        return job_data['skills']

    def get_all_skills(self):
        with self.Session() as session:
            result = session.execute(
                text("""
                    SELECT skill_name, canonical_id
                    FROM skills
                    ORDER BY skill_name, canonical_id
                """),         )
            results = result.fetchall()
        return results

    def get_all_roles(self):
        with self.Session() as session:
            result = session.execute(
                text("""
                    SELECT role_id, role_name
                    FROM role
                    ORDER BY role_id, role_name
                """),         )
            results = result.fetchall()
        return results

    def validate_role_name(self, role):
        all_roles = self.get_all_roles()
        all_role_names = {r[1] for r in all_roles}
        return role if role in all_role_names else 'Other'

    def search_similar_skills(self, query_embedding, top_k=15):
        embedding = np.array(query_embedding).tolist()
        with self.Session() as session:
            result = session.execute(
                text("""
                    SELECT skill_name, canonical_id
                    FROM skills
                    WHERE recommendable_talent_count >= 100
                    ORDER BY embedding <=> CAST(:embedding AS vector), skill_name, canonical_id
                    LIMIT :top_k
                """),
                {"embedding": str(embedding), "top_k": top_k}
            )
            results = result.fetchall()
        return results

    def search_similar_roles(self, query_embedding, top_k=5):
        embedding = np.array(query_embedding).tolist()
        with self.Session() as session:
            result = session.execute(
                text("""
                    SELECT role_id, role_name
                    FROM role
                    ORDER BY embedding <=> CAST(:embedding AS vector)
                    LIMIT :top_k
                """),
                {"embedding": str(embedding), "top_k": top_k}
            )
            results = result.fetchall()
        return results

    def enrich_llm_prompt(self, question, role_results, skill_results, client_skills, client_template, client_name):
        prompt = self.prompt.format(
            question=question,
            company=client_name,
            recommended_skills="\n".join(
                [f"Skill Name: {skill[0]}, Canonical ID: {skill[1]}" for skill in skill_results]),
            recommended_roles="\n".join([f"Role: {role[1]}, Role ID: {role[0]}" for role in role_results]),
            job_description_template=client_template.get("template",""),
            job_skill_frequency=client_skills
        )
        return prompt

    def define_skill_importance(self, skill_results):
        new_skills = [{'canonical_id': skill['canonical_id'],
                       'experience_id': skill['experience_id'],
                       'required': skill['skill_importance'] > 5,
                       'name': skill['name']}
                      for skill in skill_results
                      if skill['skill_importance'] > 1]
        return new_skills

    def preprocess_text_replacements(self, question):
        for abbreviation, full_form in self.text_replacements.items():
            question = re.sub(rf'\b{re.escape(abbreviation)}\b', full_form, question)
        return question

    def create_job_post_information(self, question, client):
        try:
            question = self.preprocess_text_replacements(question)
            query_embedding = self.embedding_model.get_embeddings([TextEmbeddingInput(question, self.task)])[0].values
            skill_results = self.search_similar_skills(query_embedding)

            role_results = self.search_similar_roles(query_embedding)
            client_template = self.all_client_jd_templates.get(client, {})
            client_skills = self.all_client_skills.get(client, {})
            client_name = client_skills.get("client_name", "")
            client_skills = {role: values for role, values in client_skills.get("skill_roles", {}).items()
                             if role in [r[1] for r in role_results[:5]]}
            prompt = self.enrich_llm_prompt(question, role_results, skill_results, client_skills, client_template,
                                            client_name)

            llm = ChatVertexAI(model="gemini-2.0-flash", temperature=0, do_sample=False, max_tokens=8192, top_p=0, seed=self.seed)
            structured_llm = llm.with_structured_output(JobPayload)
            job_data = structured_llm.invoke(prompt)
            if job_data is None:
                return {"status": 422, "message": "Failed to retrieve data from VertexAI."}, [], [], {}, ""
            job_data = job_data.model_dump()
            validated_skill_results = self.validate_skills(question, job_data['skills'])
            job_data['skills'] = self.define_skill_importance(validated_skill_results)
            job_data['role_name'] = self.validate_role_name(job_data['role_name'])
        except Exception as e:
            return {"status": 422, "message": f"Failed to generate job requirements data. Error: {e}"}, [], [], {}, ""
        return job_data, skill_results, role_results, client_skills, client_template


if __name__ == "__main__":
    job_description = """
        I want a java developer"""
    client = None
    generator = JobRequirementsBuilder(
        dbname=os.getenv("JOB_REQ_BUILDER_DATABASE_NAME") or "pgvectordb",
        user=os.getenv("JOB_REQ_BUILDER_DATABASE_USER") or "job_req_builder",
        password=os.getenv("JOB_REQ_BUILDER_DATABASE_PWD") or "mypassword",
        port=os.getenv("JOB_REQ_BUILDER_DATABASE_PORT") or 5483,
        host=os.getenv("JOB_REQ_BUILDER_DATABASE_HOST") or "localhost",
    )
    job_data = generator.create_job_post_information(job_description, client)
