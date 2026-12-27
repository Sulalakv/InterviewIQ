import re


SKILL_SEPARATORS = {
    ",", "|", ";", "•", "·", "●", "▪", "◦", "‣"
}

BRACKET_PAIRS = {
    "(": ")",
    "[": "]",
    "{": "}"
}


CATEGORY_LABELS = {
    "languages",
    "programming",
    "data analytics",
    "data analysis",
    "data analytics & sql",
    "data analytics and sql",
    "visualization",
    "visualisation",
    "data visualization",
    "data visualisation",
    "machine learning",
    "frontend (supporting)",
    "tools & practice",
    "tools and practice",
    "programming languages",
    "backend",
    "frontend",
    "databases",
    "frameworks",
    "cloud",
    "devops",
    "testing",
    "taxation & compliance",
    "accounting",
    "spreadsheets",
    "other",
    "others"
}


CATEGORY_SUFFIXES = {
    "skills",
    "competencies",
    "tools",
    "software",
    "technologies",
    "proficiencies",
    "expertise",
    "platforms"
}


def clean_skill(skill: str) -> str:

    skill = skill.strip()

    # Remove leading list markers
    skill = re.sub(
        r"^(?:[•●▪◦‣·]+\s*|[-–—]\s+)",
        "",
        skill
    )

    # Normalize repeated whitespace
    skill = re.sub(r"\s+", " ", skill)

    return skill.strip()


def remove_category_label(line: str) -> str:

    prefix, separator, content = line.partition(":")

    if not separator or not content.strip():
        return line

    label = prefix.strip().casefold()

    # Remove recognized category labels only
    if label in CATEGORY_LABELS:
        return content.strip()

    words = label.split()

    if words and words[-1] in CATEGORY_SUFFIXES:
        return content.strip()

    return line


def split_skill_items(line: str) -> list[str]:

    items = []
    current = []
    bracket_stack = []

    for char in line:

        # Track opening brackets
        if char in BRACKET_PAIRS:

            bracket_stack.append(
                BRACKET_PAIRS[char]
            )

        # Track matching closing brackets
        elif bracket_stack and char == bracket_stack[-1]:

            bracket_stack.pop()

        # Split only outside bracketed details
        if char in SKILL_SEPARATORS and not bracket_stack:

            item = "".join(current).strip()

            if item:
                items.append(item)

            current = []

        else:

            current.append(char)

    final_item = "".join(current).strip()

    if final_item:
        items.append(final_item)

    return items


def add_unique_skill(
    skills: list[str],
    skill: str
):

    skill = clean_skill(skill)

    if not skill:
        return

    normalized_skill = skill.casefold()

    if not any(
        existing.casefold() == normalized_skill
        for existing in skills
    ):

        skills.append(skill)


def merge_wrapped_skill_lines(
    lines: list[str]
) -> list[str]:

    merged_lines = []

    previous_is_bulleted_category_list = False

    bullet_pattern = r"^\s*(?:[•●▪◦‣·]|[-–—]\s+)"

    for raw_line in lines:

        if not raw_line or not raw_line.strip():

            previous_is_bulleted_category_list = False
            continue

        line = raw_line.strip()

        is_bullet = bool(
            re.match(bullet_pattern, line)
        )

        cleaned_line = clean_skill(line)

        content = remove_category_label(
            cleaned_line
        )

        has_category = content != cleaned_line

        # A new bullet or category starts a new entry
        starts_new_entry = is_bullet or has_category

        if merged_lines and not starts_new_entry:

            previous_line = merged_lines[-1].rstrip()

            ends_with_separator = previous_line.endswith(
                (",", ";", "|")
            )

            if (
                previous_is_bulleted_category_list
                or ends_with_separator
            ):

                merged_lines[-1] = (
                    previous_line + " " + line
                )

                continue

        merged_lines.append(line)

        previous_is_bulleted_category_list = (
            is_bullet
            and has_category
            and len(split_skill_items(content)) >= 2
        )

    return merged_lines


def extract_skills(
    technical_skills: list[str]
) -> list[str]:

    skills = []

    merged_lines = merge_wrapped_skill_lines(
        technical_skills
    )

    for line in merged_lines:

        if not line:
            continue

        line = clean_skill(line)

        if not line:
            continue

        line = remove_category_label(line)

        skill_items = split_skill_items(line)

        for skill in skill_items:

            add_unique_skill(skills, skill)

    return skills
