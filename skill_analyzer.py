def analyze_skills(student_skills, required_skills):

    matching = student_skills & required_skills
    missing = required_skills - student_skills
    extra = student_skills - required_skills

    if len(required_skills) == 0:
        percentage = 0
    else:
        percentage = (
            len(matching) / len(required_skills)
        ) * 100

    return {
        "matching": sorted(matching),
        "missing": sorted(missing),
        "extra": sorted(extra),
        "percentage": round(percentage, 2)
    }