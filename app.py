import streamlit as st
from streamlit_tags import st_tags
from typing import Dict, Any
import json
from talent_smart_search import create_job_post_information

# Configure wide layout and page settings
st.set_page_config(
    page_title="Job Post Generator",
    page_icon="📝",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Custom CSS styling
st.markdown("""
    <style>
        .main {max-width: 1400px; padding: 30px;}
        .header {padding-bottom: 20px;}
        .stTextArea textarea {min-height: 150px;}
        .section {padding: 20px; border-radius: 10px; background: #f9f9f9; margin: 10px 0;}
        h2 {color: #2c3e50;}
        .st-b7 {color: #2c3e50 !important;}
        [data-testid="column"] {padding: 0 30px;}
    </style>
""", unsafe_allow_html=True)

COUNTRIES = ['United States', 'Canada', 'United Kingdom', 'Germany', 'France',
             'Australia', 'Japan', 'India', 'Brazil', 'South Africa']

class SearchExperience:
    def __init__(self):
        self.clients, self.roles, self.skills = self.load_application_values()

    def display_job_post_form(self, job_data: Dict[str, Any]) -> None:
        """Render form elements based on the provided job data dictionary"""
        with st.container():
            st.markdown("---")
            st.markdown("## Generated Post Details")

            # Create columns with large gap
            col1, col2 = st.columns([3, 2], gap="large")

            with col1:
                # Basic Information Section
                st.markdown('<div class="section">', unsafe_allow_html=True)
                st.markdown("### 📝 Basic Information")
                job_data['title'] = st.text_input(
                    "Job Title",
                    value=job_data['title']
                )
                job_data['job_description'] = st.text_area(
                    "Job Description",
                    value=job_data['job_description'],
                    height=400
                )
                st.markdown('</div>', unsafe_allow_html=True)

            with col2:
                # Location & Budget Section
                st.markdown('<div class="section">', unsafe_allow_html=True)
                st.markdown("### 🛠 Role & Skills")

                required_skills = [skill['name'] for skill in job_data['skills'] if skill['required']]
                job_data['required_skills'] = st_tags(
                    label='**Required Skills**:',
                    text='Add required skills (press enter to add)',
                    value=required_skills,
                    maxtags=10
                )
                optional_skills = [skill['name'] for skill in job_data['skills'] if not skill['required']]
                job_data['optional_skills'] = st_tags(
                    label='**Optional Skills**:',
                    text='Add nice-to-have skills',
                    value=optional_skills,
                    maxtags=8
                )
                job_data['role_type'] = st.selectbox(
                    "Role Type:",
                    options=self.roles,
                    index=self.roles.index(
                        job_data['role_name']
                    )
                )
                job_data['leadership'] = st.radio(
                    "Management Experience Required:",
                    options=["Yes", "No"],
                    index=1 if job_data['management_experience'] else 0,
                    horizontal=True
                )
                st.markdown('</div>', unsafe_allow_html=True)

    @staticmethod
    def load_application_values() -> Dict[str, Any]:
        """Load default job post values from a JSON file"""
        with open('applications/templates/job_description_templates.json', 'r') as file:
            client = json.load(file).keys()
        with open('applications/templates/role_list.json', 'r') as file:
            roles = json.load(file)
        roles = [role['role_name'] for role in roles]
        with open('applications/templates/skill_list.json', 'r') as file:
            skills = json.load(file)
        skills = [skill['skill_name'] for skill in skills]
        return client, roles, skills

    def main(self):
        st.title("📋 Talent Smart Search - Job Post Generator")

        if 'submitted' not in st.session_state:
            st.session_state.submitted = False

        with st.form(key='main_form'):
            st.markdown('<div class="header">', unsafe_allow_html=True)
            client = st.selectbox(
                "Client:",
                self.clients,
            )
            prompt = st.text_area(
                "Enter your requirements:",
                placeholder="Describe the position/project you want to create...",
                height=150
            )
            submitted = st.form_submit_button("✨ Generate Post Details")

        if submitted:
            st.session_state.job_data, st.session_state.recommended_skills, st.session_state.recommended_roles, st.session_state.client_skills, st.session_state.client_jd = create_job_post_information(prompt, client)
            st.session_state.submitted = True

        if st.session_state.submitted:
            if st.session_state.job_data['status'] == 200:
                self.display_job_post_form(st.session_state.job_data)
            else:
                if "message" in st.session_state.job_data:
                    st.error(st.session_state.job_data["message"])
                else:
                    st.error("Your request was processed and it's not related to a job.")

            # Display collected data
            st.markdown("---")
            st.subheader("Current Job Post Data")
            st.json(st.session_state.job_data)

            # Display auxiliary data
            st.markdown("---")
            st.subheader("Recommended Skills")
            st.json(st.session_state.recommended_skills)
            st.markdown("---")
            st.subheader("Recommended Roles")
            st.json(st.session_state.recommended_roles)
            st.markdown("---")
            st.subheader("Client Common Skills")
            st.json(st.session_state.client_skills)
            st.markdown("---")
            st.subheader("Client Job Description Template")
            st.text(st.session_state.client_jd)


if __name__ == "__main__":
    search_experience = SearchExperience()
    search_experience.main()