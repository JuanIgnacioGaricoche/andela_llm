import json
import os
import logging
from job_requirements_builder.utils import retry_with_backoff
from google import genai
from job_requirements_builder.utils import upload_to_gcp, load_json_from_gcs
from google.genai.types import HttpOptions
import google.genai.errors as genai_errors
from job_requirements_builder.settings import (
    CLIENT_JOB_DESCRIPTION_PATH,
    JOB_DESCRIPTION_TEMPLATES,
)
from datetime import datetime


class JobRequirementsBuilder:
    def __init__(self, job_desc_file, output_file):
        self.base_dir = os.path.dirname(__file__)
        self.job_desc_file = job_desc_file
        self.output_file = output_file
        self.llm = genai.Client(http_options=HttpOptions(api_version="v1"))
        self.prompt = self.load_prompt()

    def load_prompt(self):
        prompt_path = os.path.join(
            self.base_dir, "templates", "jd_template_prompt.txt"
        )
        with open(prompt_path, "r") as file:
            return file.read()

    @retry_with_backoff(max_retries=5, exceptions=(genai_errors.ServerError,))
    def invoke_chain(self, inputs, company):
        response = self.llm.models.generate_content(
            model="gemini-1.5-pro",
            contents=[
                self.prompt.format(company=company),
                inputs,
            ],
        )
        return response.text

    @retry_with_backoff(max_retries=5, exceptions=(genai_errors.ServerError,))
    def build_skill_description(self, skill_name):
        llm = genai.Client(http_options=HttpOptions(api_version="v1"))
        context = (
            f"Additional Context: {self.additional_context.get(skill_name, '')}"
            if skill_name in self.additional_context
            else ""
        )
        prompt = f"""
        You are a experienced talent acquisition specialist who has a lot of tacit knowledge about skills. Write a description of the following skills that includes who uses it, what it is used for, and why it is important.

        The skill that you must describe is: {skill_name}.
        {context}
        """
        response = llm.models.generate_content(
            model="gemini-1.5-flash", contents=[prompt]
        )
        return response.text

    def load_job_descriptions(self):
        try:
            return load_json_from_gcs(self.job_desc_file)
        except Exception as e:
            logging.error(f"Error loading job descriptions: {e}")
            raise e

    def generate_templates(self, previous_job_data=None, incremental=True):
        """
        Generate job description templates based on client job descriptions

        Args:
            previous_job_data (dict): Dictionary of job data if provided
            incremental (bool): If True, only update templates for clients with new job descriptions
        """
        if previous_job_data is None:
            job_data = self.load_job_descriptions()
        else:
            job_data = previous_job_data

        # Load existing templates
        existing_templates = {}
        if incremental:
            try:
                existing_templates = load_json_from_gcs(self.output_file) or {}
                logging.info(
                    f"Loaded {len(existing_templates)} existing templates for incremental update"
                )
            except Exception as e:
                logging.warning(
                    f"Could not load existing templates: {e}. Will create new ones for all clients."
                )

        jd_templates = existing_templates.copy() if incremental else {}
        processed_clients = []

        for client in job_data.keys():
            should_update = True
            client_name = job_data[client]["client_name"]

            # Get current and previous job descriptions
            current_descriptions = set(job_data[client]["descriptions"])

            if incremental and client in previous_job_data:
                # Get previous descriptions for this client
                prev_descriptions = set(
                    previous_job_data.get(client, {}).get("descriptions", [])
                )

                if prev_descriptions:
                    # Check if there are any new descriptions
                    new_descriptions = current_descriptions - prev_descriptions

                    if not new_descriptions:
                        logging.info(
                            f"Skipping {client_name} - no new job descriptions detected"
                        )
                        should_update = False
                    else:
                        logging.info(
                            f"Found {len(new_descriptions)} new job descriptions for {client_name}"
                        )
                else:
                    logging.info(
                        f"No previous descriptions found for {client_name}, will generate template"
                    )

            if should_update:
                logging.info(f"Generating template for {client_name}...")

                # Create text representation of current job descriptions
                separator = f"\n{'-' * 60}\n"
                current_desc_text = separator.join(
                    job_data[client]["descriptions"]
                )

                generic_template = self.invoke_chain(
                    current_desc_text,
                    client_name,
                )

                jd_templates[client] = {
                    "template": generic_template,
                    "client_name": client_name,
                    "updated_at": datetime.now().isoformat(),
                }
                processed_clients.append(client_name)

        # Store current job data for future comparison
        self._previous_job_data = job_data

        if processed_clients:
            logging.info(
                f"Updated templates for {len(processed_clients)} clients: {', '.join(processed_clients)}"
            )
            self.save_templates(jd_templates)
        else:
            logging.info("No templates needed updates")

        return jd_templates

    def save_templates(self, jd_templates):
        logging.info("Saving templates to GCS")
        local_path = os.path.join(
            self.base_dir, "templates", "job_description_templates.json"
        )
        with open(local_path, "w", encoding="utf-8") as f:
            json.dump(jd_templates, f, indent=4, ensure_ascii=False)
        try:
            upload_to_gcp(local_path, JOB_DESCRIPTION_TEMPLATES)
        except Exception as e:
            logging.error(f"Error saving job description templates: {e}")
        logging.info(
            "Job description templates JSON file created successfully!"
        )


if __name__ == "__main__":
    builder = JobRequirementsBuilder(
        job_desc_file=CLIENT_JOB_DESCRIPTION_PATH,
        output_file=JOB_DESCRIPTION_TEMPLATES,
    )
    builder.generate_templates()
