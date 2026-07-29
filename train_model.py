import os
os.environ["NUMBA_DISABLE_JIT"] = "1"
import json
import pandas as pd
from pycaret.classification import (
    setup as clf_setup, compare_models as clf_compare_models,
    pull as clf_pull, save_model as clf_save_model
)
from pycaret.regression import (
    setup as reg_setup, compare_models as reg_compare_models,
    pull as reg_pull, save_model as reg_save_model
)

# ============================================================
# EDIT THESE SETTINGS TO MATCH YOUR DATASET, THEN RUN:
#   python train_model.py
# ============================================================
CSV_PATH = "student_performance.csv"
TARGET_COLUMN = "result"
PROBLEM_TYPE = "classification"     # "classification" or "regression"
EXCLUDE_COLUMNS = ["student_id"]
OPTIMIZE_METRIC = "Recall"          # e.g. "Accuracy", "Recall", "R2", or None
# ============================================================


def main():
    data = pd.read_csv(CSV_PATH)

    if len(data) < 30:
        print(f"ERROR: Dataset has only {len(data)} rows. Need at least 30 rows to train.")
        return

    id_columns = [col for col in data.columns if "id" in col.lower()]
    data = data.drop(columns=id_columns, errors="ignore")
    data = data.drop(columns=EXCLUDE_COLUMNS, errors="ignore")

    if PROBLEM_TYPE == "regression":
        reg_setup(data=data, target=TARGET_COLUMN, session_id=42, html=False, fold=3)
        if OPTIMIZE_METRIC:
            best_model = reg_compare_models(exclude=['catboost', 'xgboost'], turbo=True, sort=OPTIMIZE_METRIC)
        else:
            best_model = reg_compare_models(exclude=['catboost', 'xgboost'], turbo=True)
        leaderboard = reg_pull()
        reg_save_model(best_model, "saved_pipeline_regression")
        background_filename = "background_regression.csv"
    else:
        clf_setup(data=data, target=TARGET_COLUMN, session_id=42, html=False)
        if OPTIMIZE_METRIC:
            best_model = clf_compare_models(sort=OPTIMIZE_METRIC)
        else:
            best_model = clf_compare_models()
        leaderboard = clf_pull()
        clf_save_model(best_model, "saved_pipeline")
        background_filename = "background_classification.csv"

    background_sample = data.drop(columns=[TARGET_COLUMN], errors="ignore").sample(
        n=min(30, len(data)), random_state=42
    )
    background_sample.to_csv(background_filename, index=False)

    feature_columns = data.drop(columns=[TARGET_COLUMN], errors="ignore").columns.tolist()

    # Save feature info so the frontend knows what input fields to show
    with open("model_features.json", "w") as f:
        json.dump({
            "problem_type": PROBLEM_TYPE,
            "target_column": TARGET_COLUMN,
            "fields": feature_columns,
            "best_model": str(best_model),
            "leaderboard": leaderboard.reset_index().to_dict(orient="records"),
        }, f)

    print("Training complete.")
    print("Best model:", best_model)
    print("Feature columns saved:", feature_columns)


if __name__ == "__main__":
    main()
