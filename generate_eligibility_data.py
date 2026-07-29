import random
import csv

random.seed(42)

COURSES = ["Python", "Java", "Web Development", "DSA", "Machine Learning"]
QUALIFICATIONS = ["10th", "12th", "Diploma", "Degree"]

# Course difficulty settings: minimum thresholds that make someone LIKELY eligible.
COURSE_REQUIREMENTS = {
    "Python":            {"hours": 3,  "qual_rank": 0, "marks": 40},
    "Web Development":   {"hours": 3,  "qual_rank": 0, "marks": 35},
    "Java":              {"hours": 6,  "qual_rank": 1, "marks": 50},
    "DSA":               {"hours": 8,  "qual_rank": 1, "marks": 55},
    "Machine Learning":  {"hours": 10, "qual_rank": 2, "marks": 60},
}

QUAL_RANK = {"10th": 0, "12th": 1, "Diploma": 1, "Degree": 2}

N_ROWS = 3000

rows = []
for _ in range(N_ROWS):
    course = random.choice(COURSES)
    qualification = random.choice(QUALIFICATIONS)
    qualification_marks = round(random.uniform(35, 98), 1)
    hours_per_week = random.randint(1, 25)
    sleep_hours = round(random.uniform(4, 9), 1)

    req = COURSE_REQUIREMENTS[course]
    qual_rank = QUAL_RANK[qualification]

    score = 0
    score += 1 if hours_per_week >= req["hours"] else 0
    score += 1 if qual_rank >= req["qual_rank"] else 0
    score += 1 if qualification_marks >= req["marks"] else 0
    score += 1 if sleep_hours >= 6 else 0  # minor consistency signal

    noise = random.random()
    eligible = "Yes" if (score >= 3 or (score == 2 and noise > 0.5)) else "No"

    rows.append([
        course, qualification, qualification_marks,
        hours_per_week, sleep_hours, eligible
    ])

with open("student_eligibility.csv", "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow([
        "selected_course", "highest_qualification", "qualification_marks",
        "hours_per_week", "sleep_hours_per_day", "eligible"
    ])
    writer.writerows(rows)

print(f"Generated student_eligibility.csv with {N_ROWS} rows.")