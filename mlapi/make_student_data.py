import pandas as pd
import numpy as np

np.random.seed(42)
n = 400

data = pd.DataFrame({
    "student_id": range(1, n + 1),
    "study_hours_per_week": np.random.randint(1, 40, n),
    "attendance_percent": np.random.randint(50, 100, n),
    "previous_score": np.random.randint(30, 100, n),
    "sleep_hours": np.random.randint(4, 10, n),
})

# Pass/Fail depends on study hours, attendance, and previous score
pass_score = (
    data["study_hours_per_week"] * 0.5
    + data["attendance_percent"] * 0.3
    + data["previous_score"] * 0.4
    + np.random.normal(0, 10, n)
)
data["result"] = np.where(pass_score > pass_score.median(), "Pass", "Fail")

data.to_csv("student_performance.csv", index=False)
print("Created student_performance.csv with", len(data), "rows")