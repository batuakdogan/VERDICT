from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("workspaces", "0002_guest_isolation")]
    operations = [
        migrations.RunSQL(
            "GRANT SELECT ON django_migrations TO verdict_app",
            "REVOKE SELECT ON django_migrations FROM verdict_app",
        ),
    ]
