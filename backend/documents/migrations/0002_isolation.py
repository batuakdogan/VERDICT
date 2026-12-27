from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("documents", "0001_initial")]
    operations = [
        migrations.RunSQL(
            """
            ALTER TABLE documents_document ENABLE ROW LEVEL SECURITY;
            ALTER TABLE documents_document FORCE ROW LEVEL SECURITY;
            ALTER TABLE documents_clause ENABLE ROW LEVEL SECURITY;
            ALTER TABLE documents_clause FORCE ROW LEVEL SECURITY;
            CREATE POLICY own_samples ON documents_document TO verdict_app
            USING (sample IN ('nda','saas','service') AND EXISTS (
                SELECT FROM workspaces_workspace w WHERE w.id = documents_document.workspace_id
            ));
            CREATE POLICY own_clauses ON documents_clause TO verdict_app
            USING (EXISTS (
                SELECT FROM documents_document d WHERE d.id = documents_clause.document_id
            ));
            GRANT SELECT, INSERT ON documents_document, documents_clause TO verdict_app;
            GRANT UPDATE(status, error, raw, normalized, blocks) ON documents_document TO verdict_app;
            GRANT USAGE ON SEQUENCE documents_clause_id_seq TO verdict_app;
            """,
            """
            REVOKE USAGE ON SEQUENCE documents_clause_id_seq FROM verdict_app;
            REVOKE ALL ON documents_document, documents_clause FROM verdict_app;
            REVOKE UPDATE(status, error, raw, normalized, blocks) ON documents_document FROM verdict_app;
            DROP POLICY own_clauses ON documents_clause;
            DROP POLICY own_samples ON documents_document;
            ALTER TABLE documents_clause NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE documents_clause DISABLE ROW LEVEL SECURITY;
            ALTER TABLE documents_document NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE documents_document DISABLE ROW LEVEL SECURITY;
            """,
        )
    ]
