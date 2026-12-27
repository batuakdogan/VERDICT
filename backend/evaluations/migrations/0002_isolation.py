from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("evaluations", "0001_initial")]
    operations = [migrations.RunSQL(
        """
        ALTER TABLE evaluations_feedback ENABLE ROW LEVEL SECURITY;
        ALTER TABLE evaluations_feedback FORCE ROW LEVEL SECURITY;
        ALTER TABLE evaluations_candidate ENABLE ROW LEVEL SECURITY;
        ALTER TABLE evaluations_candidate FORCE ROW LEVEL SECURITY;
        CREATE POLICY reviewer ON evaluations_feedback TO verdict_app USING (
            EXISTS (SELECT FROM reviews_review r WHERE r.id = evaluations_feedback.review_id
                    AND r.workspace_id = evaluations_feedback.reviewer)
        );
        CREATE POLICY nomination ON evaluations_candidate TO verdict_app USING (
            EXISTS (SELECT FROM evaluations_feedback f WHERE f.id = evaluations_candidate.feedback_id
                    AND f.action = 'correct')
        );
        GRANT SELECT, INSERT ON evaluations_feedback, evaluations_candidate TO verdict_app;
        """,
        """
        REVOKE SELECT, INSERT ON evaluations_feedback, evaluations_candidate FROM verdict_app;
        DROP POLICY nomination ON evaluations_candidate;
        DROP POLICY reviewer ON evaluations_feedback;
        ALTER TABLE evaluations_candidate NO FORCE ROW LEVEL SECURITY;
        ALTER TABLE evaluations_candidate DISABLE ROW LEVEL SECURITY;
        ALTER TABLE evaluations_feedback NO FORCE ROW LEVEL SECURITY;
        ALTER TABLE evaluations_feedback DISABLE ROW LEVEL SECURITY;
        """
    )]
