import json
from time import sleep

from google import genai
from google.genai.types import HttpOptions
from dotenv import load_dotenv

load_dotenv()

prompt = """    
You are going to receive a handful of job description from {company}, and you need to generate a job description template personalized to them that compiles all the patterns presented:
- Use {{}} to represent the variable parts of the job descriptions.
- Keep all the parts unrelated to the position as static information within the template (such as the company's name, short description, location, etc).
- Give some instructions to the user on how to fill the template in the end of the template, and ensure that the response is clear to understand what is instruction and what is the template itself. 
- Don't add any kind of template title like "Job Description Template". Ensure that the template is the closest the provided job description.
- Add some information about how the qualifications and responsibilities are build as well. Which things are usually asked for some roles.
- Understand what the client usually highlights in their job descriptions, and how they write them.
- Don't include additional text such as "Here it is" or something that is not the template.
- Provide only the template in the result.
----------------------------------------
"""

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
