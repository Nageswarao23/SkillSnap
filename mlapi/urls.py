from django.urls import path
from . import views

urlpatterns = [
    path("csrf/", views.csrf_token_view),
    path("train/", views.train_view),
    path("predict/", views.predict_view),
    path("predict-fields/", views.predict_fields_view),
    path("copilot/", views.copilot_chat_view),
    path("history/", views.history_view),
    path("parse-intent/", views.parse_intent_view),
    path("suggest-config/", views.suggest_config_view),
    path("explain/", views.explain_prediction_view),
    path("eligibility-fields/", views.eligibility_fields_view),
    path("eligibility-predict/", views.eligibility_predict_view),
    path("eligibility-report/", views.eligibility_report_view),
    path("eligibility-history/", views.eligibility_history_view),
    path("eligibility-dashboard/", views.admin_dashboard_view),
    path("admin-login/", views.admin_login_view),
    path("admin-logout/", views.admin_logout_view),
]