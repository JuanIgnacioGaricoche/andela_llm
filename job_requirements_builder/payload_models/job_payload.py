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
    locations: List[str] = Field(description="Countries of the job following the ISO3 code. E.g.: Brazil = BRA. If it doesn't exist, the default is null,  if it is a continent or region (convert europe to Europe), use the mappings: Africa (except Egypt): DZA, AGO, BEN, BWA, IOT, BFA, BDI, CMR, CPV, CAF, TCD, COM, COG, COD, CIV, DJI, GNQ, ERI, ETH, ATF, GAB, GMB, GHA, GIN, GNB, KEN, LSO, LBR, LBY, MDG, MWI, MLI, MRT, MUS, MYT, MAR, MOZ, NAM, NER, NGA, RWA, REU, SHN, STP, SEN, SYC, SLE, SOM, ZAF, SSD, SDN, SWZ, TZA, TGO, TUN, UGA, ESH, ZMB, ZWE. Antarctica: ATA. Asia-Pacific (APAC): AFG, ASM, AUS, BGD, BTN, BRN, KHM, CHN, CXR, CCK, COK, FJI, PYF, GUM, HMD, HKG, IND, IDN, JPN, KIR, LAO, MAC, MYS, MDV, MHL, FSM, MNG, MMR, NRU, NPL, NCL, NZL, NIU, NFK, PRK, MNP, PAK, PLW, PNG, PHL, PCN, WSM, SGP, SLB, KOR, LKA, TWN, THA, TLS, TKL, TON, TUV, UMI, VUT, VNM, WLF. Caribbean: AIA, ATG, ABW, BHS, BRB, BES, VGB, CYM, CUB, CUW, DMA, DOM, GRD, GLP, HTI, JAM, MTQ, MSR, BLM, KNA, LCA, MAF, VCT, SXM, TTO, TCA, VIR. Central Asia: KAZ, KGZ, TJK, TKM, UZB. Eastern Europe: BLR, BGR, CZE, HUN, POL, MDA, ROU, RUS, SVK, UKR. European Union (EU): AUT, BEL, BGR, HRV, CYP, CZE, DNK, EST, FIN, FRA, DEU, GRC, HUN, IRL, ITA, LVA, LTU, LUX, MLT, NLD, POL, PRT, ROU, SVK, SVN, ESP, SWE. Latin America (except Caribbean): ARG, BOL, BRA, CHL, COL, ECU, GUF, PRY, PER, SUR, URY, VEN. Middle East and North Africa (MENA): DZA, BHR, DJI, EGY, IRN, IRQ, ISR, JOR, KWT, LBN, LBY, MAR, OMN, PSE, QAT, SAU, SYR, TUN, TUR, ARE, YEM. North America: BMU, CAN, GRL, MEX, USA. Oceania: AUS, CXR, CCK, FJI, PYF, GUM, HMD, KIR, MHL, FSM, NRU, NCL, NZL, NIU, NFK, MNP, PLW, PNG, PCN, WSM, SLB, TKL, TON, TUV, UMI, VUT, WLF. South Asia: AFG, BGD, BTN, IND, IRN, MDV, NPL, PAK, LKA. Southeast Asia: BRN, KHM, IDN, LAO, MYS, MMR, PHL, SGP, THA, TLS, VNM. Sub-Saharan Africa: AGO, BEN, BWA, BFA, BDI, CMR, CPV, CAF, TCD, COM, COG, COD, CIV, GNQ, ERI, ETH, GAB, GMB, GHA, GIN, GNB, KEN, LSO, LBR, MDG, MWI, MLI, MRT, MUS, MYT, MOZ, NAM, NER, NGA, REU, RWA, SHN, STP, SEN, SYC, SLE, SOM, ZAF, SSD, SDN, SWZ, TZA, TGO, UGA, ZMB, ZWE. Western Europe: AND, AUT, BEL, DNK, FIN, FRA, DEU, GIB, GRC, ISL, IRL, ITA, LIE, LUX, MLT, MCO, NLD, NOR, PRT, SMR, ESP, SWE, CHE, GBR, VAT.", default=[])
    timezone: float = Field(description="UTC Offset based of the location/country or the mentioned in the text: e.g. UTC-3 = -3.0, Brazil = -3.0", default=None)
    overlap_hours: int = Field(description="The number of hours of overlap required by the job. If it doesn't exist, the default is null.", default=None)