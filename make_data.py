import pandas as pd
import numpy as np

np.random.seed(42)
n = 500

data = pd.DataFrame({
    "customer_id": range(1000, 1000 + n),
    "age": np.random.randint(18, 70, n),
    "tenure_months": np.random.randint(1, 72, n),
    "monthly_charges": np.round(np.random.uniform(20, 120, n), 2),
    "support_calls": np.random.randint(0, 10, n),
})

# Make churn depend loosely on tenure and support calls (so there's a real pattern to learn)
churn_score = (data["support_calls"] * 2) - (data["tenure_months"] * 0.1) + np.random.normal(0, 3, n)
data["churned"] = np.where(churn_score > churn_score.median(), "Yes", "No")

data.to_csv("customers_big.csv", index=False)
print("Created customers_big.csv with", len(data), "rows")