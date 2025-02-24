import json
from time import sleep

from google import genai
from google.genai.types import HttpOptions
from dotenv import load_dotenv

load_dotenv()

with open('job_description_builder/resources/job_builder_prompt.txt', 'r') as file:
    prompt = file.read()

llm = genai.Client(http_options=HttpOptions(api_version="v1"))

def invoke_chain(inputs, company):
    response = llm.models.generate_content(
        model="gemini-1.5-pro",
        contents=[
            prompt.format(company=company),
            inputs,
        ]
    )
    return response.text

# Load job descriptions from JSON file
def load_job_descriptions(file_path):
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)

if __name__ == "__main__":
    # Load job descriptions from the JSON file
    file_path = "templates/job_description_by_client.json"
    job_data = load_job_descriptions(file_path)

    jd_templates = {}
    # Process each client's job descriptions
    for client, descriptions in job_data.items():
        print(f"Generating template for {client}...")
        generic_template = invoke_chain(f"\n{'-' * 60}\n".join(descriptions), client)
        jd_templates[client] = generic_template
        sleep(10)

    # Save the job description templates to a JSON file
    with open("templates/job_description_templates.json", "w", encoding="utf-8") as f:
        json.dump(jd_templates, f, indent=4, ensure_ascii=False)
