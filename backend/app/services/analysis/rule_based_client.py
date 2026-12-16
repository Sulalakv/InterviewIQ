
import re
from typing import Dict, Any


class RuleBasedClient:

    def analyze_resume(
        self,
        resume_data: Dict[str, Any]
    ) -> Dict[str, Any]:

        skills = resume_data.get("skills") or []
        sections = resume_data.get("sections") or {}

        summary = sections.get("summary", [])
        education = sections.get("education", [])
        experience = sections.get("experience", [])
        projects = sections.get("projects", [])
        certifications = sections.get("certifications", [])
        achievements = sections.get("achievements", [])

        strengths = []
        weaknesses = []
        recommendations = []

        # ==========================================
        # 1. SKILL COVERAGE - 25 MARKS
        # ==========================================

        skill_score = min(len(skills) * 3, 25)

        if skills:
            strengths.append(
                f"Resume lists {len(skills)} professional skills"
            )
        else:
            weaknesses.append(
                "No skills were identified in the skills section"
            )
            recommendations.append(
                "Include a clearly labelled skills section"
            )

        # ==========================================
        # 2. EDUCATION - 15 MARKS
        # ==========================================

        education_score = 15 if education else 0

        if education:
            strengths.append(
                "Education details are included"
            )
        else:
            weaknesses.append(
                "Education details were not identified"
            )
            recommendations.append(
                "Include relevant educational qualifications"
            )

        # ==========================================
        # 3. EXPERIENCE OR ACTIVITIES - 25 MARKS
        # ==========================================

        practical_content = (
            experience + projects + achievements
        )

        practical_score = min(
            len(practical_content) * 5, 25
        )

        if experience:
            strengths.append(
                "Includes professional experience"
            )

        if projects:
            strengths.append(
                "Includes project or practical work details"
            )

        if achievements:
            strengths.append(
                "Includes professional achievements"
            )

        if not practical_content:
            weaknesses.append(
                "Limited evidence of practical activities"
            )
            recommendations.append(
                "Include relevant experience, internships, "
                "volunteering, projects or achievements"
            )

        # ==========================================
        # 4. MEASURABLE ACHIEVEMENTS - 15 MARKS
        # ==========================================

        practical_text = " ".join(practical_content)

        measurable_results = re.findall(
            r"\b\d+(?:\.\d+)?\s*(?:%|percent|"
            r"clients?|customers?|students?|users?|"
            r"hours?|projects?|employees?|sales\b)",
            practical_text,
            flags=re.IGNORECASE
        )

        achievement_score = min(
            len(measurable_results) * 5, 15
        )

        if measurable_results:
            strengths.append(
                "Contains potentially measurable achievements"
            )
        else:
            recommendations.append(
                "Add measurable outcomes where relevant "
                "and factually supported"
            )

        # ==========================================
        # 5. PROFESSIONAL SUMMARY - 10 MARKS
        # ==========================================

        summary_score = 10 if summary else 0

        if summary:
            strengths.append(
                "Includes a professional summary"
            )
        else:
            recommendations.append(
                "Consider adding a concise professional summary"
            )

        # ==========================================
        # 6. SECTION COMPLETENESS - 10 MARKS
        # ==========================================

        core_sections = [
            bool(summary),
            bool(skills),
            bool(education),
            bool(practical_content)
        ]

        section_score = round(
            sum(core_sections) / len(core_sections) * 10
        )

        # ==========================================
        # 7. OVERALL SCORE
        # ==========================================

        overall_score = (
            skill_score
            + education_score
            + practical_score
            + achievement_score
            + summary_score
            + section_score
        )

        # ==========================================
        # 8. ATS READINESS ESTIMATE
        # ==========================================

        ats_score = (
            (25 if skills else 0)
            + (25 if education else 0)
            + (25 if practical_content else 0)
            + (15 if summary else 0)
            + (10 if len(sections) >= 3 else 0)
        )

        # ==========================================
        # 9. ANALYSIS DETAILS
        # ==========================================

        skill_analysis = [
            f"Detected {len(skills)} professional skills"
        ]

        if skills:
            skill_analysis.append(
                "Listed skills: " + ", ".join(skills)
            )

        experience_analysis = (
            "Professional experience information is present."
            if experience
            else "No dedicated experience section was identified."
        )

        project_analysis = (
            "Project or practical work information is present."
            if projects
            else "No dedicated project section was identified. "
                 "Projects may not be necessary for every profession."
        )

        education_analysis = (
            "Education and qualification information is present."
            if education
            else "No education section was identified."
        )

        if certifications:
            strengths.append(
                "Includes certification or training information"
            )

        # ==========================================
        # 10. RESUME QUALITY
        # ==========================================

        if overall_score >= 80:
            resume_quality = (
                "Strong resume coverage under the current "
                "rule-based scoring criteria."
            )
        elif overall_score >= 60:
            resume_quality = (
                "Good resume coverage with opportunities "
                "for improvement."
            )
        else:
            resume_quality = (
                "Several areas may require additional "
                "information or clearer organization."
            )

        # ==========================================
        # 11. FINAL RESPONSE
        # ==========================================

        return {
            "overall_score": overall_score,
            "ats_score": ats_score,
            "strengths": strengths,
            "weaknesses": weaknesses,
            "missing_skills": [],
            "skill_analysis": skill_analysis,
            "experience_analysis": experience_analysis,
            "project_analysis": project_analysis,
            "education_analysis": education_analysis,
            "resume_quality": resume_quality,
            "recommendations": recommendations,
            "suggested_roles": []
        }



if __name__ == "__main__":

    client = RuleBasedClient()

    test_resumes = {

        "Software Developer": {
            "skills": [
                "Python",
                "Django",
                "FastAPI",
                "PostgreSQL",
                "JavaScript",
                "React",
                "Git",
                "REST API",
                "SQL"
            ],
            "sections": {
                "summary": [
                    "Python Backend Developer"
                ],
                "education": [
                    "Master of Computer Applications"
                ],
                "experience": [
                    "Python Developer Intern",
                    "Developed REST APIs"
                ],
                "projects": [
                    "InterviewIQ",
                    "SyncNote",
                    "Falcon Travel and Tourism"
                ]
            }
        },

        "Accountant": {
            "skills": [
                "Accounting",
                "Tally",
                "Microsoft Excel",
                "GST",
                "Financial Reporting"
            ],
            "sections": {
                "summary": [
                    "Accounting professional"
                ],
                "education": [
                    "Bachelor of Commerce"
                ],
                "experience": [
                    "Accounts Assistant",
                    "Managed records for 50 clients",
                    "Reduced reporting errors by 20%"
                ],
                "certifications": [
                    "Tally Certification"
                ]
            }
        },

        "Teacher": {
            "skills": [
                "Communication",
                "Lesson Planning",
                "Classroom Management",
                "Student Assessment"
            ],
            "sections": {
                "summary": [
                    "Experienced mathematics teacher"
                ],
                "education": [
                    "Bachelor of Education"
                ],
                "experience": [
                    "Mathematics Teacher",
                    "Taught 120 students",
                    "Improved student performance by 25%"
                ]
            }
        },

        "Fresher": {
            "skills": [
                "Communication",
                "Microsoft Excel",
                "Teamwork"
            ],
            "sections": {
                "education": [
                    "Bachelor of Commerce"
                ]
            }
        },

        "Empty Resume": {
            "skills": [],
            "sections": {}
        }
    }

    for name, resume in test_resumes.items():

        result = client.analyze_resume(resume)

        print("\n" + "=" * 50)
        print(name.upper())
        print("=" * 50)

        for key, value in result.items():
            print(f"{key}: {value}")

