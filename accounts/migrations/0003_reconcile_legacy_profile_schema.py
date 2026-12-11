"""Bring older databases forward to the current accounts models.

Some deployed databases recorded the initial migration before the patient,
doctor, department, and unique-email schema was added. This migration repairs
the physical schema without dropping legacy columns or user data.
"""
from django.db import migrations


def reconcile_schema(apps, schema_editor):
    connection = schema_editor.connection
    user_model = apps.get_model("accounts", "User")
    expected_models = [
        apps.get_model("accounts", "Department"),
        apps.get_model("accounts", "Patient"),
        apps.get_model("accounts", "Doctor"),
    ]

    with connection.cursor() as cursor:
        existing_tables = set(connection.introspection.table_names(cursor))

    # Create missing profile tables, but leave every existing table and column intact.
    for model in expected_models:
        if model._meta.db_table not in existing_tables:
            schema_editor.create_model(model)
            existing_tables.add(model._meta.db_table)

    user_table = user_model._meta.db_table
    if user_table not in existing_tables:
        raise RuntimeError("Cannot repair healthcare profiles because the accounts user table is missing.")

    with connection.cursor() as cursor:
        constraints = connection.introspection.get_constraints(cursor, user_table)
        has_unique_email = any(
            constraint.get("unique") and constraint.get("columns") == ["email"]
            for constraint in constraints.values()
        )
        if has_unique_email:
            return

        # Refuse to add a unique constraint if existing data would be rejected.
        cursor.execute(
            f"SELECT COUNT(*) FROM ("
            f"SELECT LOWER(email) FROM {connection.ops.quote_name(user_table)} "
            "GROUP BY LOWER(email) HAVING COUNT(*) > 1"
            ") AS duplicate_emails"
        )
        duplicate_groups = cursor.fetchone()[0]
        if duplicate_groups:
            raise RuntimeError(
                "Cannot add unique email constraint: existing accounts contain duplicate email addresses. "
                "Resolve those duplicates, then rerun this migration. No user rows were deleted."
            )

    # A unique index enforces the model's unique email contract without a table
    # rebuild on SQLite, which would otherwise discard the legacy phone column.
    index_name = connection.ops.quote_name("accounts_user_email_unique")
    quoted_table = connection.ops.quote_name(user_table)
    quoted_email = connection.ops.quote_name("email")
    with connection.cursor() as cursor:
        cursor.execute(f"CREATE UNIQUE INDEX {index_name} ON {quoted_table} ({quoted_email})")


class Migration(migrations.Migration):
    dependencies = [("accounts", "0002_alter_user_managers")]

    operations = [migrations.RunPython(reconcile_schema, reverse_code=migrations.RunPython.noop)]
