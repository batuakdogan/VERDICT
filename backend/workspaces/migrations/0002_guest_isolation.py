from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("workspaces", "0001_initial")]
    operations = [
        # The extension may already be shared. Never drop it on rollback.
        migrations.RunSQL("CREATE EXTENSION IF NOT EXISTS vector", migrations.RunSQL.noop),
        migrations.RunSQL(
            """
            ALTER TABLE workspaces_guestsession ENABLE ROW LEVEL SECURITY;
            ALTER TABLE workspaces_guestsession FORCE ROW LEVEL SECURITY;
            ALTER TABLE workspaces_workspace ENABLE ROW LEVEL SECURITY;
            ALTER TABLE workspaces_workspace FORCE ROW LEVEL SECURITY;

            CREATE POLICY guest_token ON workspaces_guestsession FOR SELECT TO verdict_app
            USING (token_digest = current_setting('verdict.token_digest', true)
                   AND expires_at > statement_timestamp());
            CREATE POLICY guest_create ON workspaces_guestsession FOR INSERT TO verdict_app
            WITH CHECK (workspace_id::text = current_setting('verdict.workspace', true)
                        AND token_digest = current_setting('verdict.token_digest', true)
                        AND expires_at > statement_timestamp());
            CREATE POLICY workspace_create ON workspaces_workspace FOR INSERT TO verdict_app
            WITH CHECK (id::text = current_setting('verdict.workspace', true));
            CREATE POLICY workspace_read ON workspaces_workspace FOR SELECT TO verdict_app
            USING (id::text = current_setting('verdict.workspace', true)
                   AND EXISTS (SELECT 1 FROM workspaces_guestsession s
                               WHERE s.workspace_id = workspaces_workspace.id));

            GRANT SELECT, INSERT ON workspaces_workspace, workspaces_guestsession TO verdict_app;
            """,
            """
            REVOKE SELECT, INSERT ON workspaces_workspace, workspaces_guestsession FROM verdict_app;
            DROP POLICY workspace_read ON workspaces_workspace;
            DROP POLICY workspace_create ON workspaces_workspace;
            DROP POLICY guest_create ON workspaces_guestsession;
            DROP POLICY guest_token ON workspaces_guestsession;
            ALTER TABLE workspaces_workspace NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE workspaces_workspace DISABLE ROW LEVEL SECURITY;
            ALTER TABLE workspaces_guestsession NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE workspaces_guestsession DISABLE ROW LEVEL SECURITY;
            """,
        ),
    ]
