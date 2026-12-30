import json
from pathlib import Path

FILE_NAME = Path(__file__).with_name("students.json")


def load_students():
    try:
        with open(FILE_NAME, "r", encoding="utf-8") as file:
            return json.load(file)

    except FileNotFoundError:
        return []


def save_student(student):
    students = load_students()

    students.append(student)

    with open(FILE_NAME, "w", encoding="utf-8") as file:
        json.dump(students, file, indent=4)