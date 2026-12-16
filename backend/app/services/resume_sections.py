
import re


SECTION_HEADINGS = {
    # ==========================================
    # SUMMARY
    # ==========================================

    "PROFESSIONAL SUMMARY": "summary",
    "SUMMARY": "summary",
    "PROFILE": "summary",
    "PROFESSIONAL PROFILE": "summary",
    "PERSONAL PROFILE": "summary",
    "CAREER SUMMARY": "summary",
    "CAREER OBJECTIVE": "summary",
    "OBJECTIVE": "summary",
    "ABOUT ME": "summary",
    "EXECUTIVE SUMMARY": "summary",

    # ==========================================
    # PROFESSIONAL SKILLS
    # ==========================================

    "TECHNICAL SKILLS": "technical_skills",
    "CORE SKILLS": "technical_skills",
    "SKILLS": "technical_skills",
    "KEY SKILLS": "technical_skills",
    "CORE COMPETENCIES": "technical_skills",
    "KEY COMPETENCIES": "technical_skills",
    "COMPETENCIES": "technical_skills",
    "TECHNICAL PROFICIENCIES": "technical_skills",
    "TECHNICAL EXPERTISE": "technical_skills",
    "TECHNOLOGIES": "technical_skills",
    "PROFESSIONAL SKILLS": "technical_skills",
    "SOFT SKILLS": "technical_skills",
    "HARD SKILLS": "technical_skills",
    "TRANSFERABLE SKILLS": "technical_skills",
    "INTERPERSONAL SKILLS": "technical_skills",
    "COMMUNICATION SKILLS": "technical_skills",
    "COMPUTER SKILLS": "technical_skills",
    "MANAGEMENT SKILLS": "technical_skills",
    "LEADERSHIP SKILLS": "technical_skills",
    "TEACHING SKILLS": "technical_skills",
    "CLINICAL SKILLS": "technical_skills",
    "NURSING SKILLS": "technical_skills",
    "ACCOUNTING SKILLS": "technical_skills",
    "FINANCIAL SKILLS": "technical_skills",
    "MARKETING SKILLS": "technical_skills",
    "SALES SKILLS": "technical_skills",
    "ADMINISTRATIVE SKILLS": "technical_skills",
    "SKILLS AND COMPETENCIES": "technical_skills",
    "AREAS OF EXPERTISE": "technical_skills",

    # ==========================================
    # EDUCATION
    # ==========================================

    "EDUCATION": "education",
    "ACADEMIC BACKGROUND": "education",
    "ACADEMIC QUALIFICATIONS": "education",
    "EDUCATIONAL QUALIFICATIONS": "education",
    "EDUCATIONAL BACKGROUND": "education",
    "QUALIFICATIONS": "education",
    "PROFESSIONAL QUALIFICATIONS": "education",
    "EDUCATION AND QUALIFICATIONS": "education",

    # ==========================================
    # EXPERIENCE
    # ==========================================

    "EXPERIENCE": "experience",
    "WORK EXPERIENCE": "experience",
    "PROFESSIONAL EXPERIENCE": "experience",
    "EMPLOYMENT HISTORY": "experience",
    "WORK HISTORY": "experience",
    "CAREER HISTORY": "experience",
    "RELEVANT EXPERIENCE": "experience",
    "INTERNSHIPS": "experience",
    "INTERNSHIP EXPERIENCE": "experience",
    "TEACHING EXPERIENCE": "experience",
    "CLINICAL EXPERIENCE": "experience",
    "NURSING EXPERIENCE": "experience",
    "RESEARCH EXPERIENCE": "experience",
    "INDUSTRIAL EXPERIENCE": "experience",
    "VOLUNTEER EXPERIENCE": "experience",
    "VOLUNTEERING": "experience",
    "VOLUNTARY WORK": "experience",
    "FREELANCE EXPERIENCE": "experience",
    "LEADERSHIP EXPERIENCE": "experience",

    # ==========================================
    # PROJECTS
    # ==========================================

    "PROJECTS": "projects",
    "PERSONAL PROJECTS": "projects",
    "ACADEMIC PROJECTS": "projects",
    "TECHNICAL PROJECTS": "projects",
    "PROFESSIONAL PROJECTS": "projects",
    "RESEARCH PROJECTS": "projects",
    "KEY PROJECTS": "projects",
    "FINAL YEAR PROJECT": "projects",
    "PORTFOLIO PROJECTS": "projects",

    # ==========================================
    # CERTIFICATIONS AND TRAINING
    # ==========================================

    "CERTIFICATIONS": "certifications",
    "CERTIFICATES": "certifications",
    "CERTIFICATIONS AND TRAINING": "certifications",
    "PROFESSIONAL CERTIFICATIONS": "certifications",
    "TRAINING": "certifications",
    "PROFESSIONAL TRAINING": "certifications",
    "PROFESSIONAL DEVELOPMENT": "certifications",
    "COURSES": "certifications",
    "WORKSHOPS": "certifications",
    "LICENSES": "certifications",
    "LICENCES": "certifications",
    "LICENSES AND CERTIFICATIONS": "certifications",

    # ==========================================
    # ACHIEVEMENTS
    # ==========================================

    "ACHIEVEMENTS": "achievements",
    "AWARDS": "achievements",
    "AWARDS AND HONORS": "achievements",
    "AWARDS AND HONOURS": "achievements",
    "CAREER ACHIEVEMENTS": "achievements",
    "PROFESSIONAL ACHIEVEMENTS": "achievements",
    "ACADEMIC ACHIEVEMENTS": "achievements",
    "SALES ACHIEVEMENTS": "achievements",
    "ACCOMPLISHMENTS": "achievements",

    # ==========================================
    # RESEARCH AND PUBLICATIONS
    # ==========================================

    "PUBLICATIONS": "publications",
    "RESEARCH PUBLICATIONS": "publications",
    "RESEARCH PAPERS": "publications",
    "CONFERENCE PRESENTATIONS": "publications",

    # ==========================================
    # OTHER SECTIONS
    # ==========================================

    "LANGUAGES": "languages",
    "LANGUAGES KNOWN": "languages",
    "LANGUAGE PROFICIENCY": "languages",
    "INTERESTS": "interests",
    "HOBBIES": "interests",
    "HOBBIES AND INTERESTS": "interests",
    "CONTACT INFORMATION": "contact",
    "CONTACT DETAILS": "contact",
    "PERSONAL DETAILS": "personal_details",
    "PERSONAL INFORMATION": "personal_details",
    "REFERENCES": "references",
    "DECLARATION": "declaration",
}


def normalize_heading(line: str) -> str:

    line = line.strip()

    # Remove leading bullets
    line = re.sub(
        r"^[•●▪◦\-–—]+\s*", "", line
    )

    # Remove trailing heading punctuation
    line = line.rstrip(":").strip()

    # Normalize ampersands
    line = line.replace("&", " AND ")

    # Normalize multiple spaces
    line = re.sub(r"\s+", " ", line)

    return line.upper()


def extract_sections(text: str) -> dict[str, list[str]]:

    sections = {}
    current_section = None

    for line in text.splitlines():

        line = line.strip()

        if not line:
            continue

        heading = normalize_heading(line)

        # Identify recognized section headings
        if heading in SECTION_HEADINGS:

            current_section = SECTION_HEADINGS[heading]

            sections.setdefault(current_section, [])

            continue

        # Store content under its section
        if current_section:
            sections[current_section].append(line)

    return sections


if __name__ == "__main__":

    test_resumes = {

        "Software Developer": """
        PROFESSIONAL SUMMARY
        Python Backend Developer

        CORE SKILLS
        Python, FastAPI, Django, PostgreSQL

        EDUCATION
        Master of Computer Applications

        PROJECTS
        InterviewIQ
        SyncNote
        """,

        "Accountant": """
        CAREER SUMMARY
        Accounting professional

        ACCOUNTING SKILLS
        Tally, GST, Microsoft Excel

        PROFESSIONAL QUALIFICATIONS
        Bachelor of Commerce

        WORK HISTORY
        Accounts Assistant

        PROFESSIONAL CERTIFICATIONS
        Tally Certification
        """,

        "Teacher": """
        PROFESSIONAL PROFILE
        Mathematics Teacher

        TEACHING SKILLS
        Lesson Planning, Classroom Management

        SOFT SKILLS
        Communication, Patience

        TEACHING EXPERIENCE
        Mathematics Teacher at ABC School

        EDUCATIONAL QUALIFICATIONS
        Bachelor of Education
        """,

        "Nurse": """
        PROFILE
        Registered Nurse

        CLINICAL SKILLS
        Patient Care, First Aid, Documentation

        CLINICAL EXPERIENCE
        Staff Nurse at ABC Hospital

        EDUCATION
        Bachelor of Science in Nursing

        LICENSES & CERTIFICATIONS
        Registered Nursing License
        """,

        "Fresher": """
        CAREER OBJECTIVE
        Seeking an entry-level opportunity

        KEY COMPETENCIES
        Communication, Teamwork, Excel

        ACADEMIC QUALIFICATIONS
        Bachelor of Commerce

        VOLUNTEER EXPERIENCE
        College Event Coordinator

        ACADEMIC ACHIEVEMENTS
        Best Student Award
        """
    }

    for name, text in test_resumes.items():

        result = extract_sections(text)

        print("\n" + "=" * 50)
        print(name.upper())
        print("=" * 50)

        for section, content in result.items():
            print(f"{section}: {content}")
