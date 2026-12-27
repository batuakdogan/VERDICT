from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("reviews", "0001_initial")]
    operations = [
        migrations.RunSQL(
            """
            ALTER TABLE reviews_review ENABLE ROW LEVEL SECURITY;
            ALTER TABLE reviews_review FORCE ROW LEVEL SECURITY;
            CREATE POLICY own_reviews ON reviews_review TO verdict_app USING (
              EXISTS (SELECT FROM workspaces_workspace w WHERE w.id = reviews_review.workspace_id)
              AND (document_id IS NULL OR EXISTS (
                SELECT FROM documents_document d WHERE d.id = reviews_review.document_id
                  AND d.workspace_id = reviews_review.workspace_id
              ))
            );
            GRANT SELECT, INSERT ON reviews_review TO verdict_app;
            GRANT SELECT, INSERT, UPDATE(used) ON reviews_meter TO verdict_app;
            """,
            """
            REVOKE SELECT, INSERT, UPDATE(used) ON reviews_meter FROM verdict_app;
            REVOKE SELECT, INSERT ON reviews_review FROM verdict_app;
            DROP POLICY own_reviews ON reviews_review;
            ALTER TABLE reviews_review NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE reviews_review DISABLE ROW LEVEL SECURITY;
            """,
        )
    ]
