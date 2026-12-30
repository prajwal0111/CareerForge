from careers import CAREERS


def get_valid_number(message):
    while True:
        try:
            number = int(input(message))

            if number < 0:
                print("Number cannot be negative")
            else:
                return number

        except ValueError:
            print("Please enter a valid number")


def get_student_skills():
    skills = set()

    n = get_valid_number("How many skills do you know? ")

    for i in range(n):
        while True:
            skill = input(f"Enter skill {i + 1}: ").strip().lower()

            if skill:
                skills.add(skill)
                break

            print("Skill cannot be empty")

    return skills


def select_career():
    career_names = list(CAREERS.keys())

    print("\n===== SELECT CAREER =====")

    for i, career in enumerate(career_names, start=1):
        print(f"{i}. {career}")

    while True:
        choice = get_valid_number("Enter your choice: ")

        if 1 <= choice <= len(career_names):
            return career_names[choice - 1]

        print("Invalid career choice")