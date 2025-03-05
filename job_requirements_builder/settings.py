import os

SKILLS_LIST_PATH = os.getenv('SKILLS_LIST_PATH', 'job_requirements_builder/skill_list.json')
ROLES_LIST_PATH = os.getenv('ROLES_LIST_PATH', 'job_requirements_builder/role_list.json')
CLIENT_JOB_DESCRIPTION_PATH = os.getenv('CLIENT_JOB_DESCRIPTION_PATH', 'job_requirements_builder/templates/job_description_by_client.json')
CLIENT_SKILL_PATH = os.getenv('CLIENT_SKILL_PATH', 'job_requirements_builder/client_skills.json')
BUCKET_NAME = os.getenv('BUCKET_NAME', 'andela-data-science-playground')
ENV_NAME = os.getenv('DEPLOYMENT_ENVIRONMENT', 'local')
JOB_DESCRIPTION_TEMPLATES = os.getenv('JOB_DESCRIPTION_TEMPLATES', 'job_requirements_builder/templates/job_description_templates.json')