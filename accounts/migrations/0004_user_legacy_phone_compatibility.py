"""Keep the legacy User.phone column compatible with current inserts."""
from django.db import migrations, models


def add_phone_column_if_missing(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    table = User._meta.db_table
    connection = schema_editor.connection
    with connection.cursor() as cursor:
        columns = {column.name for column in connection.introspection.get_table_description(cursor, table)}
    if "phone" in columns:
        return

    phone_field = models.CharField(max_length=24, blank=True, default="")
    phone_field.set_attributes_from_name("phone")
    phone_field.model = User
    schema_editor.add_field(User, phone_field)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0003_reconcile_legacy_profile_schema")]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunPython(add_phone_column_if_missing, reverse_code=migrations.RunPython.noop),
            ],
            state_operations=[
                migrations.AddField(
                    model_name="user",
                    name="phone",
                    field=models.CharField(blank=True, default="", max_length=24),
                ),
            ],
        ),
    ]
