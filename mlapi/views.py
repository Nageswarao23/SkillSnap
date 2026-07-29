from pycaret.regression import setup as reg_setup, compare_models as reg_compare_models, pull as reg_pull, save_model as reg_save_model, load_model as reg_load_model, predict_model as reg_predict_model
from django.http import JsonResponse, FileResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from pycaret.classification import setup, compare_models, pull, save_model, load_model, predict_model
import pandas as pd
import json
import os
os.environ["NUMBA_DISABLE_JIT"] = "1"
import shap
import numpy as np
import io
from groq import Groq
from .models import TrainingRun, EligibilityCheck
from django.utils import timezone
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from django.contrib.auth import authenticate, login, logout
from .ratelimit import rate_limit
from django.contrib.auth import authenticate, login, logout


@ensure_csrf_cookie
def csrf_token_view(request):
    """
    Call this once when the frontend loads. It sets the csrftoken cookie
    in the browser, which the frontend then reads and sends back on every
    POST request via the X-CSRFToken header.
    """
    return JsonResponse({"detail": "CSRF cookie set"})


# Same course requirement thresholds used to generate the training data,
# reused here to identify exactly which areas a student falls short on.
COURSE_REQUIREMENTS = {
    "Python":            {"hours": 3,  "qual_rank": 0, "marks": 40},
    "Web Development":   {"hours": 3,  "qual_rank": 0, "marks": 35},
    "Java":              {"hours": 6,  "qual_rank": 1, "marks": 50},
    "DSA":               {"hours": 8,  "qual_rank": 1, "marks": 55},
    "Machine Learning":  {"hours": 10, "qual_rank": 2, "marks": 60},
}
QUAL_RANK = {"10th": 0, "12th": 1, "Diploma": 1, "Degree": 2}


@rate_limit(max_calls=5, period=300)
def train_view(request):
    if request.method == "POST" and request.FILES.get("file"):
        uploaded_file = request.FILES["file"]
        data = pd.read_csv(uploaded_file)
    else:
        uploaded_file = None
        data = pd.read_csv("customers_big.csv")

    target_column = request.POST.get("target", "churned")
    problem_type = request.POST.get("problem_type", "classification")

    if len(data) < 30:
        return JsonResponse({
            "error": f"Your dataset has only {len(data)} rows. Please upload a dataset with at least 30 rows for reliable training."
        }, status=400)

    id_columns = [col for col in data.columns if "id" in col.lower()]
    data = data.drop(columns=id_columns, errors="ignore")

    exclude_columns_raw = request.POST.get("exclude_columns", "")
    exclude_columns = [c.strip() for c in exclude_columns_raw.split(",") if c.strip()]
    data = data.drop(columns=exclude_columns, errors="ignore")

    optimize_metric = request.POST.get("optimize_metric", "") or None

    if problem_type == "regression":
        clf = reg_setup(data=data, target=target_column, session_id=42, html=False, fold=3)
        if optimize_metric:
            best_model = reg_compare_models(exclude=['catboost', 'xgboost'], turbo=True, sort=optimize_metric)
        else:
            best_model = reg_compare_models(exclude=['catboost', 'xgboost'], turbo=True)
        leaderboard = reg_pull()
        reg_save_model(best_model, "saved_pipeline_regression")
    else:
        clf = setup(data=data, target=target_column, session_id=42, html=False)
        if optimize_metric:
            best_model = compare_models(sort=optimize_metric)
        else:
            best_model = compare_models()
        leaderboard = pull()
        save_model(best_model, "saved_pipeline")

    result = leaderboard.reset_index().to_dict(orient="records")
    background_sample = data.drop(columns=[target_column], errors="ignore").sample(n=min(30, len(data)), random_state=42)
    background_filename = "background_regression.csv" if problem_type == "regression" else "background_classification.csv"
    background_sample.to_csv(background_filename, index=False)

    result = leaderboard.reset_index().to_dict(orient="records")

    feature_importance = []
    try:
        importances = best_model.feature_importances_
        feature_names = data.drop(columns=[target_column]).columns.tolist()
        feature_importance = [
            {"feature": name, "importance": float(score)}
            for name, score in zip(feature_names, importances)
        ]
        feature_importance.sort(key=lambda x: x["importance"], reverse=True)
    except AttributeError:
        feature_importance = []

    dataset_name = uploaded_file.name if uploaded_file else "customers_big.csv"

    primary_metric = None
    if result:
        if problem_type == "regression":
            primary_metric = result[0].get("R2")
        else:
            primary_metric = result[0].get("Accuracy")

    model_filename = "saved_pipeline_regression" if problem_type == "regression" else "saved_pipeline"

    TrainingRun.objects.create(
        dataset_name=dataset_name,
        target_column=target_column,
        problem_type=problem_type,
        best_model_name=str(best_model)[:250],
        model_file=model_filename,
        primary_metric=primary_metric
    )

    return JsonResponse({
        "best_model": str(best_model),
        "leaderboard": result,
        "feature_importance": feature_importance,
        "problem_type": problem_type
    })


def predict_fields_view(request):
    try:
        with open("model_features.json") as f:
            info = json.load(f)
        return JsonResponse(info)
    except FileNotFoundError:
        return JsonResponse(
            {"error": "Model not trained yet. Run: python manage.py train_model"},
            status=400
        )


def predict_view(request):
    body = json.loads(request.body)
    problem_type = body.pop("problem_type", "classification")

    input_df = pd.DataFrame([body])

    if problem_type == "regression":
        model = reg_load_model("saved_pipeline_regression")
        prediction = reg_predict_model(model, data=input_df)
        result = prediction.to_dict(orient="records")[0]
        return JsonResponse({
            "prediction": result.get("prediction_label"),
            "score": None
        })
    else:
        model = load_model("saved_pipeline")
        prediction = predict_model(model, data=input_df)
        result = prediction.to_dict(orient="records")[0]
        return JsonResponse({
            "prediction": result.get("prediction_label"),
            "score": result.get("prediction_score")
        })


@rate_limit(max_calls=20, period=60)
def explain_prediction_view(request):
    body = json.loads(request.body)
    problem_type = body.pop("problem_type", "classification")

    input_df = pd.DataFrame([body])

    if problem_type == "regression":
        model = reg_load_model("saved_pipeline_regression")
        background_filename = "background_regression.csv"
    else:
        model = load_model("saved_pipeline")
        background_filename = "background_classification.csv"

    try:
        background = pd.read_csv(background_filename)
        available_cols = [c for c in input_df.columns if c in background.columns]
        background = background[available_cols]

        if problem_type == "regression":
            predict_fn = lambda x: model.predict(pd.DataFrame(x, columns=available_cols))
        else:
            def predict_fn(x):
                df = pd.DataFrame(x, columns=available_cols)
                probs = model.predict_proba(df)
                return probs[:, 1] if probs.shape[1] > 1 else probs[:, 0]

        explainer = shap.KernelExplainer(predict_fn, background)
        shap_values = explainer.shap_values(input_df[available_cols], nsamples=100)

        values = shap_values[0].tolist() if hasattr(shap_values[0], "tolist") else list(shap_values[0])

        explanation = [
            {"feature": name, "impact": float(val), "value": float(input_df.iloc[0][name])}
            for name, val in zip(available_cols, values)
        ]
        explanation.sort(key=lambda x: abs(x["impact"]), reverse=True)

        return JsonResponse({"explanation": explanation})
    except FileNotFoundError:
        return JsonResponse({"error": "Please train a model first before requesting an explanation."}, status=400)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


@rate_limit(max_calls=15, period=60)
def copilot_chat_view(request):
    body = json.loads(request.body)
    user_message = body.get("message", "")

    course_info = ", ".join(COURSE_REQUIREMENTS.keys())

    system_prompt = (
        f"You are a helpful assistant for SkillSnap, a coaching institute. "
        f"You help students with questions about course eligibility and the courses offered. "
        f"The available courses are: {course_info}. "
        f"Answer clearly and concisely. If asked about eligibility requirements, mention that "
        f"the exact requirements depend on their scores and the Eligibility Checker tool on this page can give a precise answer."
    )

    try:
        client = Groq(api_key=os.environ.get("GROQ_API_KEY"))
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ]
        )
        reply = response.choices[0].message.content
    except Exception as e:
        print("copilot_chat_view error:", e)
        reply = "Sorry, I couldn't reach the AI service right now. Please try again in a moment."

    return JsonResponse({"reply": reply})


def history_view(request):
    runs = TrainingRun.objects.all().order_by("-created_at")[:20]
    data = [
        {
            "id": r.id,
            "dataset_name": r.dataset_name,
            "target_column": r.target_column,
            "problem_type": r.problem_type,
            "best_model_name": r.best_model_name,
            "primary_metric": r.primary_metric,
            "created_at": r.created_at.strftime("%Y-%m-%d %H:%M"),
        }
        for r in runs
    ]
    return JsonResponse({"runs": data})


@rate_limit(max_calls=15, period=60)
def parse_intent_view(request):
    body = json.loads(request.body)
    user_text = body.get("text", "")
    available_columns = body.get("columns", [])

    system_prompt = f"""You are a configuration parser for an AutoML tool.
The dataset has these columns: {available_columns}

Given the user's plain-English description, output ONLY a JSON object (no other text) with these keys:
- "target_column": the column name from the list above that best matches what they want to predict
- "problem_type": either "classification" or "regression"
- "exclude_columns": a list of column names from the list above that the user EXPLICITLY asked to ignore or exclude. Do NOT include any column the user did not explicitly mention. If the user did not mention excluding anything, return an empty list.
- "optimize_metric": one of "Accuracy", "Recall", "Precision", "AUC", "F1", "R2", "MAE" - whichever best matches their priority, or null if not specified

Only use column names that exist in the list above. If unsure about target_column, pick the most likely one. Never guess additional columns to exclude beyond what the user explicitly named."""

    try:
        client = Groq(api_key=os.environ.get("GROQ_API_KEY"))
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_text}
            ],
            response_format={"type": "json_object"}
        )
        parsed = json.loads(response.choices[0].message.content)
    except Exception as e:
        print("parse_intent_view error:", e)
        parsed = {"error": "Could not reach the AI service. Please fill in the fields manually."}

    return JsonResponse(parsed)


def eligibility_fields_view(request):
    try:
        with open("model_features_eligibility.json") as f:
            info = json.load(f)
        return JsonResponse(info)
    except FileNotFoundError:
        return JsonResponse(
            {"error": "Eligibility model not trained yet. Run: python train_eligibility_model.py"},
            status=400
        )


VALID_QUALIFICATIONS = {"10th", "12th", "Diploma", "Degree"}


def validate_eligibility_input(body):
    """Returns a list of human-readable validation errors, empty if input is valid."""
    errors = []

    student_name = body.get("student_name", "").strip()
    if not student_name:
        errors.append("Student name is required.")
    elif len(student_name) > 255:
        errors.append("Student name is too long.")

    course = body.get("selected_course")
    if not course:
        errors.append("Please select a course.")
    elif course not in COURSE_REQUIREMENTS:
        errors.append(f"'{course}' is not a recognized course.")

    def check_range(field, label, low, high):
        value = body.get(field, None)
        if value is None or value == "":
            errors.append(f"{label} is required.")
            return
        try:
            num = float(value)
        except (TypeError, ValueError):
            errors.append(f"{label} must be a number.")
            return
        if num < low or num > high:
            errors.append(f"{label} must be between {low} and {high}.")

    check_range("qualification_marks", "Qualification marks/CGPA", 0, 100)
    check_range("hours_per_week", "Hours per week", 0, 168)
    check_range("sleep_hours_per_day", "Sleep hours per day", 0, 24)

    qualification = body.get("highest_qualification")
    if not qualification:
        errors.append("Please select your highest qualification.")
    elif qualification not in VALID_QUALIFICATIONS:
        errors.append(f"'{qualification}' is not a recognized qualification.")

    return errors


@rate_limit(max_calls=20, period=60)
def eligibility_predict_view(request):
    body = json.loads(request.body)

    validation_errors = validate_eligibility_input(body)
    if validation_errors:
        return JsonResponse({"error": " ".join(validation_errors)}, status=400)

    try:
        model = load_model("saved_pipeline_eligibility")
    except Exception:
        return JsonResponse(
            {"error": "Eligibility model not trained yet. Run: python train_eligibility_model.py"},
            status=400
        )

    student_name = body.get("student_name", "").strip()
    selected_course = body.get("selected_course")

    base_student = {
        "highest_qualification": body.get("highest_qualification"),
        "qualification_marks": float(body.get("qualification_marks", 0)),
        "hours_per_week": float(body.get("hours_per_week", 0)),
        "sleep_hours_per_day": float(body.get("sleep_hours_per_day", 0)),
    }

    input_df = pd.DataFrame([{"selected_course": selected_course, **base_student}])
    prediction = predict_model(model, data=input_df)
    result = prediction.to_dict(orient="records")[0]
    eligible = result.get("prediction_label")
    confidence = result.get("prediction_score")

    alternative_courses = []
    if eligible != "Yes":
        all_courses = list(COURSE_REQUIREMENTS.keys())
        other_courses = [c for c in all_courses if c != selected_course]
        if other_courses:
            alt_df = pd.DataFrame([
                {"selected_course": c, **base_student} for c in other_courses
            ])
            alt_predictions = predict_model(model, data=alt_df)
            alt_results = alt_predictions.to_dict(orient="records")
            for course_name, row in zip(other_courses, alt_results):
                if row.get("prediction_label") == "Yes":
                    alternative_courses.append({
                        "course": course_name,
                        "confidence": row.get("prediction_score")
                    })
            alternative_courses.sort(key=lambda x: x["confidence"], reverse=True)

    try:
        EligibilityCheck.objects.create(
            student_name=student_name,
            selected_course=selected_course,
            highest_qualification=base_student["highest_qualification"],
            qualification_marks=base_student["qualification_marks"],
            hours_per_week=base_student["hours_per_week"],
            sleep_hours_per_day=base_student["sleep_hours_per_day"],
            eligible=eligible,
            confidence=confidence,
            alternative_courses=alternative_courses,
        )
    except Exception as e:
        print("Could not save EligibilityCheck record:", e)

    return JsonResponse({
        "eligible": eligible,
        "confidence": confidence,
        "alternative_courses": alternative_courses
    })


def eligibility_history_view(request):
    checks = EligibilityCheck.objects.all()[:100]
    data = [
        {
            "id": c.id,
            "student_name": c.student_name,
            "selected_course": c.selected_course,
            "eligible": c.eligible,
            "confidence": c.confidence,
            "alternative_courses": c.alternative_courses,
            "created_at": c.created_at.strftime("%Y-%m-%d %H:%M"),
        }
        for c in checks
    ]
    return JsonResponse({"checks": data})


@rate_limit(max_calls=10, period=60)
def eligibility_report_view(request):
    body = json.loads(request.body)

    student_name = body.get("student_name", "").strip() or "Student"
    course = body.get("selected_course")
    qualification = body.get("highest_qualification")
    qualification_marks = float(body.get("qualification_marks", 0))
    hours_per_week = float(body.get("hours_per_week", 0))
    sleep_hours = float(body.get("sleep_hours_per_day", 0))
    eligible = body.get("eligible")
    confidence = body.get("confidence")
    alternative_courses = body.get("alternative_courses", [])

    req = COURSE_REQUIREMENTS.get(course, {})
    qual_rank = QUAL_RANK.get(qualification, 0)

    gaps = []
    if req:
        if hours_per_week < req["hours"]:
            gaps.append(f"Weekly study time is {hours_per_week:.0f} hours, recommended is at least {req['hours']} hours for {course}.")
        if qual_rank < req["qual_rank"]:
            gaps.append(f"Current qualification ({qualification}) is below the typically recommended level for {course}.")
        if qualification_marks < req["marks"]:
            gaps.append(f"Qualification marks/CGPA ({qualification_marks:.1f}) is below the recommended {req['marks']} for {course}.")

    alt_text = ""
    if alternative_courses:
        alt_names = ", ".join(a["course"] for a in alternative_courses)
        alt_text = f"Based on your current profile, you are already eligible for: {alt_names}."

    note = ""
    try:
        client = Groq(api_key=os.environ.get("GROQ_API_KEY"))
        if eligible == "Yes":
            prompt = (
                f"Write a short, warm congratulations note (3-4 sentences) addressed to {student_name}, "
                f"who is eligible to join the {course} course at a coaching institute. Be encouraging and "
                f"mention a bright future ahead. Keep it concise and motivating, no headers, no markdown."
            )
        else:
            gap_text = " ".join(gaps) if gaps else "Some areas need improvement before joining."
            prompt = (
                f"Write a short, encouraging note (4-5 sentences) addressed to {student_name}, who is not yet "
                f"eligible for the {course} course. Areas to improve: {gap_text} {alt_text} Be supportive, not "
                f"discouraging, and tell them exactly what to focus on to become eligible soon. If alternative "
                f"courses were mentioned, encourage them to consider starting there. No headers, no markdown, "
                f"just a warm paragraph."
            )
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": "You are a supportive academic counselor writing a short note for a student report."},
                {"role": "user", "content": prompt}
            ]
        )
        note = response.choices[0].message.content.strip()
    except Exception as e:
        print("eligibility_report_view Groq error:", e)
        if eligible == "Yes":
            note = (
                f"Congratulations, {student_name}! You have met the requirements to join the {course} course. "
                f"This is a great step toward building your skills and a bright future ahead. "
                f"Work hard, stay curious, and make the most of this opportunity!"
            )
        else:
            note = (
                f"Hi {student_name}, you're not quite eligible for {course} yet, but don't worry, with a bit "
                f"more preparation you'll get there. Focus on the areas listed below, and consider retaking "
                f"the assessment once you've improved. {alt_text} We believe in your potential!"
            )

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, topMargin=50, bottomMargin=50)
    styles = getSampleStyleSheet()
    story = []

    title_style = ParagraphStyle('TitleStyle', parent=styles['Title'], textColor=colors.HexColor("#4f46e5"))
    story.append(Paragraph("SkillSnap - Course Eligibility Report", title_style))
    story.append(Paragraph(f"Prepared for: {student_name}", styles['Normal']))
    story.append(Spacer(1, 16))

    verdict_color = colors.HexColor("#059669") if eligible == "Yes" else colors.HexColor("#dc2626")
    verdict_text = "ELIGIBLE" if eligible == "Yes" else "NOT YET ELIGIBLE"
    verdict_style = ParagraphStyle('Verdict', parent=styles['Heading1'], textColor=verdict_color)
    story.append(Paragraph(f"{verdict_text} for {course}", verdict_style))
    if confidence is not None:
        story.append(Paragraph(f"Confidence: {float(confidence) * 100:.1f}%", styles['Normal']))
    story.append(Spacer(1, 16))

    data = [
        ["Field", "Value"],
        ["Student Name", student_name],
        ["Selected Course", course],
        ["Highest Qualification", qualification],
        ["Qualification Marks/CGPA", f"{qualification_marks:.1f}"],
        ["Hours per Week", f"{hours_per_week:.0f}"],
        ["Sleep Hours per Day", f"{sleep_hours:.1f}"],
    ]
    table = Table(data, colWidths=[220, 220])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#4f46e5")),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f4f6")]),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(table)
    story.append(Spacer(1, 20))

    if eligible != "Yes" and gaps:
        story.append(Paragraph("Areas to Improve", styles['Heading2']))
        for gap in gaps:
            story.append(Paragraph(f"- {gap}", styles['Normal']))
        story.append(Spacer(1, 16))

    if eligible != "Yes" and alternative_courses:
        story.append(Paragraph("Courses You're Currently Eligible For", styles['Heading2']))
        alt_data = [["Course", "Confidence"]]
        for a in alternative_courses:
            alt_data.append([a["course"], f"{a['confidence'] * 100:.1f}%"])
        alt_table = Table(alt_data, colWidths=[220, 220])
        alt_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#059669")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f4f6")]),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        story.append(alt_table)
        story.append(Spacer(1, 16))

    note_heading = "Congratulations!" if eligible == "Yes" else "Your Path Forward"
    story.append(Paragraph(note_heading, styles['Heading2']))
    story.append(Paragraph(note, styles['Normal']))

    doc.build(story)
    buffer.seek(0)

    safe_name = student_name.replace(' ', '_')
    filename = f"eligibility_report_{safe_name}_{course.replace(' ', '_')}.pdf"
    return FileResponse(buffer, as_attachment=True, filename=filename)


@rate_limit(max_calls=15, period=60)
def suggest_config_view(request):
    body = json.loads(request.body)
    columns = body.get("columns", [])
    sample_rows = body.get("sample_rows", [])

    system_prompt = f"""You are helping configure an AutoML tool. 
Given these column names: {columns}
And these sample rows: {sample_rows}

Guess the most likely column the user would want to predict (the target), and whether this is a "classification" (categories, Yes/No, labels) or "regression" (predicting a number/amount) problem.

Output ONLY a JSON object with keys: "target_column" and "problem_type". No other text."""

    try:
        client = Groq(api_key=os.environ.get("GROQ_API_KEY"))
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": "Suggest the target column and problem type based on the data above."}
            ],
            response_format={"type": "json_object"}
        )
        parsed = json.loads(response.choices[0].message.content)
    except Exception as e:
        print("suggest_config_view error:", e)
        parsed = {"error": "Could not parse configuration"}

    return JsonResponse(parsed)


@rate_limit(max_calls=5, period=60)
def admin_login_view(request):
    body = json.loads(request.body)
    username = body.get("username", "")
    password = body.get("password", "")

    user = authenticate(request, username=username, password=password)
    if user is not None and user.is_staff:
        login(request, user)
        return JsonResponse({"success": True})
    return JsonResponse({"success": False, "error": "Invalid username or password."}, status=401)


def admin_logout_view(request):
    logout(request)
    return JsonResponse({"success": True})


def admin_dashboard_view(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Not authenticated"}, status=401)

    checks = EligibilityCheck.objects.all()
    total_checks = checks.count()

    eligible_count = checks.filter(eligible="Yes").count()
    not_eligible_count = checks.filter(eligible="No").count()

    course_counts = {}
    for c in checks:
        course_counts[c.selected_course] = course_counts.get(c.selected_course, 0) + 1

    popular_courses = sorted(course_counts.items(), key=lambda x: x[1], reverse=True)
    popular_courses = [{"course": name, "count": count} for name, count in popular_courses]

    recent_checks = checks.order_by("-created_at")[:50]
    recent_data = [
        {
            "id": c.id,
            "student_name": c.student_name,
            "selected_course": c.selected_course,
            "eligible": c.eligible,
            "confidence": c.confidence,
            "created_at": c.created_at.strftime("%Y-%m-%d %H:%M"),
        }
        for c in recent_checks
    ]

    return JsonResponse({
        "total_checks": total_checks,
        "eligible_count": eligible_count,
        "not_eligible_count": not_eligible_count,
        "popular_courses": popular_courses,
        "recent_checks": recent_data,
    })