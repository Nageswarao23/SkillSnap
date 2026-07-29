from pycaret.classification import setup, compare_models, pull
import pandas as pd

# Load our bigger dataset
data = pd.read_csv("customers_big.csv")

# Drop customer_id since it's just an identifier, not useful for prediction
data = data.drop(columns=["customer_id"])

# Set up PyCaret: tell it the data and the target column to predict
clf = setup(data=data, target="churned", session_id=42)

# Automatically train and compare multiple models
best_model = compare_models()

# Print the leaderboard
leaderboard = pull()
print("\n\nFINAL LEADERBOARD:")
print(leaderboard)

print("\n\nBest model selected:", best_model)