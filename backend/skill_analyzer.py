def analyze_skills(student_skills, required_skills):

    matching = student_skills & required_skills
    missing = required_skills - student_skills
    extra = student_skills - required_skills

    if required_skills:
        percentage = len(matching) / len(required_skills) * 100
    else:
        percentage = 0

    return {
        "matching": sorted(matching),
        "missing": sorted(missing),
        "extra": sorted(extra),
        "percentage": round(percentage, 2)
    }