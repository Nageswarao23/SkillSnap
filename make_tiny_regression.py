import pandas as pd
import numpy as np

np.random.seed(42)
n = 50

data = pd.DataFrame({
    "age": np.random.randint(18, 70, n),
    "tenure_months": np.random.randint(1, 72, n),
    "support_calls": np.random.randint(0, 10, n),
})

data["monthly_charges"] = (
    30 + data["tenure_months"] * 0.5 + data["age"] * 0.3
    - data["support_calls"] * 1.2 + np.random.normal(0, 5, n)
).round(2)

data.to_csv("tiny_regression.csv", index=False)
print("Created tiny_regression.csv with", len(data), "rows")