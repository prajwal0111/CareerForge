from careers import CAREERS
from skill_analyzer import analyze_skills
from utils import get_valid_number, get_student_skills, select_career
from storage import save_student, load_students


def display_report(student):
    report = student["report"]

    print("\n===== SKILL GAP REPORT =====")

    print("Name:", student["name"])
    print("College:", student["college"])
    print("Career:", student["career"])

    print("Known Skills:", ", ".join(student["skills"]))
    print("Matching Skills:", ", ".join(report["matching"]))
    print("Missing Skills:", ", ".join(report["missing"]))
    print("Extra Skills:", ", ".join(report["extra"]))

    print(f"Skill Match: {report['percentage']:.2f}%")


def register_student():
    name = input("Enter your name: ").strip()
    college = input("Enter your college: ").strip()

    if not name or not college:
        print("Name and college cannot be empty")
        return

    career = select_career()

    student_skills = get_student_skills()

    required_skills = CAREERS[career]

    report = analyze_skills(student_skills, required_skills)

    student = {
        "name": name,
        "college": college,
        "career": career,
        "skills": sorted(student_skills),
        "report": report
    }

    save_student(student)

    display_report(student)

    print("\nStudent profile saved successfully!")


def view_students():
    students = load_students()

    if not students:
        print("No student records found")
        return

    for student in students:
        display_report(student)


def main():
    while True:
        print("\n===== AI CAREER ASSISTANT =====")
        print("1. Register Student")
        print("2. View Saved Reports")
        print("3. Exit")

        choice = get_valid_number("Enter your choice: ")

        if choice == 1:
            register_student()

        elif choice == 2:
            view_students()

        elif choice == 3:
            print("Thank you for using Career Assistant")
            break

        else:
            print("Invalid choice")


if __name__ == "__main__":
    main()