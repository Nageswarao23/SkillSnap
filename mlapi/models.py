from django.db import models


class TrainingRun(models.Model):
    dataset_name = models.CharField(max_length=255)
    target_column = models.CharField(max_length=255)
    problem_type = models.CharField(max_length=50)
    best_model_name = models.CharField(max_length=255)
    model_file = models.CharField(max_length=255)
    primary_metric = models.FloatField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.dataset_name} ({self.created_at:%Y-%m-%d %H:%M})"


class EligibilityCheck(models.Model):
    student_name = models.CharField(max_length=255)
    selected_course = models.CharField(max_length=100)
    highest_qualification = models.CharField(max_length=50)
    qualification_marks = models.FloatField()
    hours_per_week = models.FloatField()
    sleep_hours_per_day = models.FloatField()
    eligible = models.CharField(max_length=10)
    confidence = models.FloatField(null=True, blank=True)
    alternative_courses = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.student_name} - {self.selected_course} - {self.eligible}"

    class Meta:
        ordering = ["-created_at"]