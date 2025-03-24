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


class JobDescriptionBuilder:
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

    def generate_templates(self, job_data=None, full_load=False):
        """
        Generate job description templates based on client job descriptions

        Args:
            job_data (dict): Dictionary of job data if provided
            full_load (bool): If false, only update templates for clients with changed descriptions
        """
        if job_data is None:
            job_data = self.load_job_descriptions()

        # Load existing templates if doing incremental update
        existing_templates = {}
        if not full_load:
            try:
                existing_templates = load_json_from_gcs(self.output_file) or {}
                logging.info(
                    f"Loaded {len(existing_templates)} existing templates for incremental update"
                )
            except Exception as e:
                logging.warning(
                    f"Could not load existing templates: {e}. Will create new ones for all clients."
                )

        jd_templates = existing_templates.copy() if full_load else {}

        # Track which clients were processed
        processed_clients = []

        for client in job_data.keys():
            # Check if we should update this client's template
            should_update = True

            if not full_load and client in existing_templates:
                # Calculate a hash of the current descriptions to detect changes
                current_desc_text = f"\n{'-' * 60}\n".join(
                    job_data[client]["descriptions"]
                )
                current_hash = hash(current_desc_text)

                # If we have a stored hash for comparison
                if (
                    hasattr(self, "_desc_hashes")
                    and client in self._desc_hashes
                ):
                    # Only update if the hash has changed significantly
                    if self._desc_hashes[client] == current_hash:
                        logging.info(
                            f"Skipping {job_data[client]['client_name']} - no significant changes detected"
                        )
                        should_update = False

                # Store the current hash for future comparisons
                if not hasattr(self, "_desc_hashes"):
                    self._desc_hashes = {}
                self._desc_hashes[client] = current_hash

            if should_update:
                logging.info(
                    f"Generating template for {job_data[client]['client_name']}..."
                )
                generic_template = self.invoke_chain(
                    f"\n{'-' * 60}\n".join(job_data[client]["descriptions"]),
                    job_data[client]["client_name"],
                )

                jd_templates[client] = {
                    "template": generic_template,
                    "client_name": job_data[client]["client_name"],
                    "updated_at": datetime.now().isoformat(),
                }
                processed_clients.append(client)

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
    builder = JobDescriptionBuilder(
        job_desc_file=CLIENT_JOB_DESCRIPTION_PATH,
        output_file=JOB_DESCRIPTION_TEMPLATES,
    )
    builder.generate_templates()
