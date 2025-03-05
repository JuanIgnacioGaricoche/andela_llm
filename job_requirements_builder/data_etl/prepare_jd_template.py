import json
import os
import logging
from job_requirements_builder.utils import retry_with_backoff
from google import genai
from job_requirements_builder.utils import upload_to_gcp, load_json_from_gcs
from google.genai.types import HttpOptions
import google.genai.errors as genai_errors
from job_requirements_builder.settings import CLIENT_JOB_DESCRIPTION_PATH, JOB_DESCRIPTION_TEMPLATES
from dotenv import load_dotenv
load_dotenv()

class JobDescriptionBuilder:
    def __init__(self, prompt_file, job_desc_file, output_file):
        self.base_dir = os.path.dirname(__file__)
        self.prompt_file = prompt_file
        self.job_desc_file = job_desc_file
        self.output_file = output_file
        self.llm = genai.Client(http_options=HttpOptions(api_version="v1"))
        self.prompt = self.load_prompt()

    def load_prompt(self):
        with open(self.prompt_file, 'r') as file:
            return file.read()

    @retry_with_backoff(max_retries=5, exceptions=(genai_errors.ServerError,))
    def invoke_chain(self, inputs, company):
        response = self.llm.models.generate_content(
            model="gemini-1.5-pro",
            contents=[
                self.prompt.format(company=company),
                inputs,
            ]
        )
        return response.text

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
            model="gemini-1.5-flash",
            contents=[prompt]
        )
        return response.text

    def load_job_descriptions(self):
        try:
            return load_json_from_gcs(self.job_desc_file)
        except Exception as e:
            logging.error(f"Error loading job descriptions: {e}")
            raise e

    def generate_templates(self):
        job_data = self.load_job_descriptions()
        jd_templates = {}
        for client in job_data.keys():
            print(f"Generating template for {job_data[client]['client_name']}...")
            generic_template = self.invoke_chain(f"\n{'-' * 60}\n".join(job_data[client]['descriptions']),
                                                 job_data[client]['client_name'])
            jd_templates[client] = {'template': generic_template, 'client_name': job_data[client]['client_name']}
        self.save_templates(jd_templates)

    def save_templates(self, jd_templates):
        logging.info('Saving templates to GCS')
        local_path = os.path.join(self.base_dir, 'templates', 'job_description_templates.json')
        with open(local_path, "w", encoding="utf-8") as f:
            json.dump(jd_templates, f, indent=4, ensure_ascii=False)
        try:
            upload_to_gcp(local_path, JOB_DESCRIPTION_TEMPLATES)
        except Exception as e:
            logging.error(f"Error saving job description templates: {e}")
        logging.info("Job description templates JSON file created successfully!")

if __name__ == "__main__":
    builder = JobDescriptionBuilder(
        prompt_file='templates/jd_template_prompt.txt',
        job_desc_file=CLIENT_JOB_DESCRIPTION_PATH,
        output_file=JOB_DESCRIPTION_TEMPLATES
    )
    builder.generate_templates()