
import re


def clean_skill(skill: str) -> str:
    skill = skill.strip()

    # Remove leading bullet symbols
    skill = re.sub(
        r"^[•●▪◦‣\-–—]+\s*", "", skill
    )

    # Normalize extra whitespace
    skill = re.sub(r"\s+", " ", skill)

    return skill.strip()


def add_unique_skill(skills: list[str], skill: str):
    skill = clean_skill(skill)

    if skill and not any(
        existing.casefold() == skill.casefold()
        for existing in skills
    ):
        skills.append(skill)


def extract_skills(technical_skills: list[str]) -> list[str]:
    skills = []

    for line in technical_skills:
        line = clean_skill(line)

        if not line:
            continue

        # Remove category labels
        # Example: Languages: Python, JavaScript
        if ":" in line:
            _, line = line.split(":", 1)

        # Support multiple skill separators
        skill_list = re.split(r"[,|;•·●▪◦‣]", line)

        for skill in skill_list:
            add_unique_skill(skills, skill)

    return skills


if __name__ == "__main__":

    technical_skills = [
        "Languages: Python, JavaScript, SQL, C",
        "Backend: FastAPI, Django, Flask",
        "Databases: PostgreSQL, MySQL, SQLite",
        "• Python",
        "• PYTHON",
        "React.js | HTML5 | CSS3",
        "Git; GitHub",
        "Docker · AWS",
        "• NumPy, Pandas",
        "WebSockets",
        "C++",
        "C#",
        "REST API design"
    ]

    result = extract_skills(technical_skills)

    print("Detected skills:", result)
    print("Total skills:", len(result))
