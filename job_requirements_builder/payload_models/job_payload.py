from enum import Enum
from typing import List

from pydantic import BaseModel, Field

class JobSkill(BaseModel):
    canonical_id: str = Field(description="The canonical ID of the skill")
    name: str = Field(description="The name of the skill")
    skill_importance: int = Field(description="The importance of the skill for the job (1-10)")
    experience_id: int = Field(description="The experience level required for the skill (1-5)")

class JobSkillValidatorPayload(BaseModel):
    skills: List[JobSkill] = Field(description="A list of skills required for the job")
    status: int = Field(description="If the request was successful or not (200 for success, 422 for failure)")

class JobPayload(BaseModel):
    title: str = Field(description="The job title")
    job_description: str = Field(description="A detailed description of the job")
    role_name: str = Field(description="The name of the role")
    management_experience: bool = Field(description="Indicates if management experience is required")
    skills: List[JobSkill] = Field(description="A list of skills required for the job")
    status: int = Field(description="If the request was successful or not (200 for success, 422 for failure)")
    years_work_experience: int = Field(description="The number of years of work experience required for the job")
    locations: List[str] = Field(description="Countries of the job following the ISO3 code. E.g.: Brazil = BRA. If it doesn't exist, the default is null,  if it is a continent or region, like Europe, use all the ISO3 code for that continent or region. If it is Latam, use all the countries from Latin America", default=[])
    timezone: float = Field(description="UTC Offset based of the location/country or the mentioned in the text: e.g. UTC-3 = -3.0, Brazil = -3.0", default=None)
    overlap_hours: int = Field(description="The number of hours of overlap required by the job. If it doesn't exist, the default is null.", default=None)