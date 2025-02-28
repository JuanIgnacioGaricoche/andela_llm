import json
import pandas as pd
from sqlalchemy import create_engine, text
import os

from job_requirements_builder.settings import SKILLS_LIST_PATH
from job_requirements_builder.utils import upload_to_gcp
from dotenv import load_dotenv
load_dotenv()
from google import genai
from google.genai.types import HttpOptions
from tqdm import tqdm
import time
import google.genai.errors as genai_errors

class SkillDescriber:
    def __init__(self):
        self.base_dir = os.path.dirname(__file__)

        self.additional_context = {
            "Less": "LeSS (Large-Scale Scrum) is an agile framework designed to scale Scrum practices across multiple teams, maintaining the core principles of one-team Scrum while fostering collaboration and alignment across all teams working on a single product. By focusing on a unified Product Backlog, one Product Owner, and cross-functional teams, LeSS ensures that all teams work together toward delivering a common, shippable product increment every Sprint. It introduces key practices like coordinated Sprint Planning, shared Daily Scrums, and overall retrospectives to improve system-wide performance, enabling organizations to scale agile efficiently while maintaining adaptability and focus.",
            "Travis": "Travis CI is a powerful CI/CD tool designed for a seamless developer experience with minimal configuration. By using a simple YAML syntax, developers can automate complex workflows and reduce configuration overhead, perfect for small-to-midsize teams. With features like parallel builds, build matrix, continuous analysis, and powerful integrations, Travis CI enables faster, more reliable deployments. It supports 30+ languages, secure secrets management, and Docker compatibility, while providing easy scaling through cloud environments. For enterprise-level needs, it offers customization and integration with GitHub Enterprise, ensuring high security and smooth deployment workflows.",
            "R": "R is a powerful programming language and environment for statistical computing and graphics. Widely used in academia, research, and data science, R offers a rich ecosystem of packages and libraries for data manipulation, visualization, and analysis. With its functional programming paradigm and extensive statistical capabilities, R is ideal for exploratory data analysis, statistical modeling, and machine learning. Its flexibility, extensibility, and open-source nature make it a popular choice for statisticians, data scientists, and researchers worldwide.",
            "Phoenix": "Phoenix is a web development framework built on the Elixir programming language, designed for building scalable, fault-tolerant applications. Leveraging the power of the Erlang VM, Phoenix provides high performance, low-latency web services with real-time capabilities. With features like channels for WebSocket communication, presence tracking, and seamless integration with Elixir's functional programming model, Phoenix enables developers to create robust, maintainable web applications. Its focus on developer productivity, performance, and reliability makes it a top choice for building modern, responsive web services.",
            "Jasmine": "Jasmine is a behavior-driven development framework for testing JavaScript code. It provides a clean, expressive syntax for writing test cases and assertions, making it easy to define and run tests in a structured, readable format. Jasmine's test runner and built-in matchers simplify the testing process, allowing developers to focus on writing effective tests for their code. With features like spies, mocks, and asynchronous testing support, Jasmine enables comprehensive testing of frontend and backend JavaScript applications, ensuring high code quality and reliability.",
            "Alloy": "Alloy is a declarative modeling language for specifying complex systems and analyzing their properties. Developed at MIT, Alloy uses first-order logic and relational algebra to describe structures, constraints, and behaviors of software systems. By providing a formal, executable specification language, Alloy enables developers to model, simulate, and verify system designs, detecting errors and inconsistencies early in the development process. Its lightweight syntax, automatic analysis tools, and visual representation make Alloy a powerful tool for software modeling, design validation, and requirements engineering.",
            "Chef": "Chef is a powerful automation platform that transforms infrastructure into code, enabling organizations to manage, configure, and deploy servers and applications at scale. By defining infrastructure as code, Chef automates the provisioning, configuration, and management of servers, ensuring consistency, reliability, and scalability across environments. With features like cookbooks, recipes, and resources, Chef simplifies the process of defining infrastructure policies and workflows, reducing manual errors and improving operational efficiency. Its integration with cloud platforms, version control systems, and monitoring tools makes Chef a popular choice for DevOps teams and infrastructure automation.",
            "Espresso.js": "Espresso.js is a lightweight MVC framework designed for speed and simplicity, inspired by Backbone and React. At under 500 lines and 3KB gzipped, it focuses on unidirectional data flow like Flux while keeping performance and memory efficiency at its core. With zero dependencies and no templating language, it leverages the DOM directly, making it easy for designers to mock up interactive sites. Espresso.js provides a clean and intuitive way to manage views and controllers, with automatic DOM node binding, child controller management, and event handling—all wrapped in a minimal, easy-to-understand API. Perfect for developers who need a fast, dependency-free solution to build scalable, interactive web apps.",
        }
        self.db_url = f"postgresql://{os.getenv('JOBS_DB_USER')}:{os.getenv('JOBS_DB_PWD')}@{os.getenv('JOBS_DB_HOST')}:{os.getenv('JOBS_DB_PORT')}/{os.getenv('JOBS_DB_NAME')}"
        self.engine = create_engine(self.db_url)

    def load_skill_list(self):
        sql_file_path = os.path.join(self.base_dir, '..', 'resources', 'valid_skills.sql')
        with open(sql_file_path, "r") as file:
            sql_query = text(file.read())
        with self.engine.connect() as connection:
            result = connection.execute(sql_query)
            df = pd.DataFrame(result.fetchall(), columns=result.keys())
        return df.loc[df.name.isin(self.additional_context.keys()).values.argsort()[::-1]].reset_index(drop=True)

    def build_skill_description(self, skill_name):
        llm = genai.Client(http_options=HttpOptions(api_version="v1"))
        context = f"Additional Context: {self.additional_context.get(skill_name, '')}" if skill_name in self.additional_context else ""
        prompt = f"""
        You are a experienced talent acquisition specialist who has a lot of tacit knowledge about skills. Write a description of the following skills that includes who uses it, what it is used for, and why it is important.

        The skill that you must describe is: {skill_name}.
        {context}
        """
        try:
            response = llm.models.generate_content(
                model="gemini-1.5-flash",
                contents=[
                    prompt
                ]
            )
        except genai_errors.ServerError as e:
            print(e)
            time.sleep(60)
            return self.build_skill_description(skill_name)
        return response.text

    def run(self):
        skill_df = self.load_skill_list()
        skill_list_path = os.path.join(self.base_dir, 'templates', 'skill_list.json')
        skill_list = json.load(open(skill_list_path, "r")) if os.path.exists(skill_list_path) else []
        for skill_id, skill_name, skill_canonical_id in tqdm(skill_df.to_numpy(), desc="Processing skills"):
            if skill_name in [skill["skill_name"] for skill in skill_list]:
                continue
            skill_description = self.build_skill_description(skill_name)
            skill_list.append(
                {"skill_name": skill_name, "canonical_id": skill_canonical_id, "skill_description": skill_description,
                 "skill_id": skill_id})
            with open(skill_list_path, "w") as json_file:
                json.dump(skill_list, json_file, indent=4)
        upload_to_gcp(skill_list_path, SKILLS_LIST_PATH)
        print("Skill list JSON file created successfully!")
        
if __name__ == "__main__":
    describer = SkillDescriber()
    describer.run()