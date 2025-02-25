import json
from time import sleep
from dotenv import load_dotenv
load_dotenv()
from google import genai
from google.genai.types import HttpOptions

class JobDescriptionBuilder:
    def __init__(self, prompt_file, job_desc_file, output_file):
        self.prompt_file = prompt_file
        self.job_desc_file = job_desc_file
        self.output_file = output_file
        self.llm = genai.Client(http_options=HttpOptions(api_version="v1"))
        self.prompt = self.load_prompt()

    def load_prompt(self):
        with open(self.prompt_file, 'r') as file:
            return file.read()

    def invoke_chain(self, inputs, company):
        response = self.llm.models.generate_content(
            model="gemini-1.5-pro",
            contents=[
                self.prompt.format(company=company),
                inputs,
            ]
        )
        return response.text

    def load_job_descriptions(self):
        with open(self.job_desc_file, "r", encoding="utf-8") as f:
            return json.load(f)

    def generate_templates(self):
        job_data = self.load_job_descriptions()
        jd_templates = {}
        for client, descriptions in job_data.items():
            print(f"Generating template for {client}...")
            generic_template = self.invoke_chain(f"\n{'-' * 60}\n".join(descriptions), client)
            jd_templates[client] = generic_template
            sleep(10)
        self.save_templates(jd_templates)

    def save_templates(self, jd_templates):
        with open(self.output_file, "w", encoding="utf-8") as f:
            json.dump(jd_templates, f, indent=4, ensure_ascii=False)

if __name__ == "__main__":
    builder = JobDescriptionBuilder(
        prompt_file='templates/jd_template_prompt.txt',
        job_desc_file='templates/job_description_by_client.json',
        output_file='templates/job_description_templates.json'
    )
    builder.generate_templates()
