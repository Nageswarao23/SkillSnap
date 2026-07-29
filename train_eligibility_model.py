import os
os.environ["NUMBA_DISABLE_JIT"] = "1"
import json
import pandas as pd
from pycaret.classification import (
    setup as clf_setup, compare_models as clf_compare_models,
    pull as clf_pull, save_model as clf_save_model,
    predict_model as clf_predict_model, get_config
)
from sklearn.metrics import confusion_matrix, classification_report

# ============================================================
CSV_PATH = "student_eligibility.csv"
TARGET_COLUMN = "eligible"
OPTIMIZE_METRIC = "Accuracy"
# ============================================================


def main():
    data = pd.read_csv(CSV_PATH)

    if len(data) < 30:
        print(f"ERROR: Dataset has only {len(data)} rows. Need at least 30 rows to train.")
        return

    categorical_cols = ["selected_course", "highest_qualification"]

    clf_setup(
        data=data,
        target=TARGET_COLUMN,
        session_id=42,
        html=False,
        categorical_features=categorical_cols,
    )

    if OPTIMIZE_METRIC:
        best_model = clf_compare_models(sort=OPTIMIZE_METRIC)
    else:
        best_model = clf_compare_models()

    leaderboard = clf_pull()
    clf_save_model(best_model, "saved_pipeline_eligibility")

    # ---- Confusion matrix + classification report on the held-out test set ----
    test_data = get_config('X_test').copy()
    test_data[TARGET_COLUMN] = get_config('y_test')
    predictions = clf_predict_model(best_model, data=test_data)

    y_true = test_data[TARGET_COLUMN]
    y_pred = predictions['prediction_label']

    cm = confusion_matrix(y_true, y_pred, labels=["No", "Yes"])
    print("\nConfusion Matrix (rows = actual, cols = predicted) [No, Yes]:")
    print(cm)
    print("\nClassification Report:")
    print(classification_report(y_true, y_pred))

    background_sample = data.drop(columns=[TARGET_COLUMN], errors="ignore").sample(
        n=min(30, len(data)), random_state=42
    )
    background_sample.to_csv("background_eligibility.csv", index=False)

    feature_columns = data.drop(columns=[TARGET_COLUMN], errors="ignore").columns.tolist()

    with open("model_features_eligibility.json", "w") as f:
        json.dump({
            "target_column": TARGET_COLUMN,
            "fields": feature_columns,
            "courses": sorted(data["selected_course"].unique().tolist()),
            "qualifications": sorted(data["highest_qualification"].unique().tolist()),
            "best_model": str(best_model),
            "leaderboard": leaderboard.reset_index().to_dict(orient="records"),
            "confusion_matrix": cm.tolist(),
        }, f)

    print("\nTraining complete.")
    print("Best model:", best_model)
    print("Feature columns saved:", feature_columns)


if __name__ == "__main__":
    main()