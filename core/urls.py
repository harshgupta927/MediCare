from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("coming-soon/", views.coming_soon, name="coming_soon"),
    path("admin-dashboard/", views.admin_dashboard, name="admin_dashboard"),
    path("admin-reports/", views.admin_reports, name="admin_reports"),
    path("admin-reports/export.csv", views.admin_reports_export, name="admin_reports_export"),
    path("admin-departments/", views.admin_departments, name="admin_departments"),
    path("admin-departments/create/", views.admin_department_create, name="admin_department_create"),
    path("admin-departments/<int:department_id>/update/", views.admin_department_update, name="admin_department_update"),
    path("admin-departments/<int:department_id>/delete/", views.admin_department_delete, name="admin_department_delete"),
    path("admin-audit-logs/", views.admin_audit_logs, name="admin_audit_logs"),
    path("admin-audit-logs/export.csv", views.admin_audit_logs_export, name="admin_audit_logs_export"),
    path("admin-settings/", views.admin_settings, name="admin_settings"),
    path("admin-directory/", views.admin_directory, name="admin_directory"),
    path("admin-verification/", views.admin_doctor_verification, name="admin_doctor_verification"),
    path("admin-verification/<int:doctor_id>/document/", views.doctor_credential_document, name="doctor_credential_document"),
    path("admin-dashboard/doctors/<int:doctor_id>/review/", views.review_doctor, name="review_doctor"),
    path("admin-dashboard/export.csv", views.admin_export_csv, name="admin_export_csv"),
]
