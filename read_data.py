import pandas as pd

data = pd.read_csv("customers.csv")

print("Here's the data:")
print(data)

print("\nBasic info:")
print(data.info())
print("\nTarget column detected: 'churned'")
print("\nHow many customers churned vs stayed:")
print(data["churned"].value_counts())

churn_rate = (data["churned"] == "Yes").mean() * 100
print(f"\nChurn rate: {churn_rate:.1f}%")