from django.db import migrations


FORWARD = """
CREATE INDEX IF NOT EXISTS patrol_wo_site_status_created_idx
    ON patrol_workorder (site_id, status, created_at DESC, id DESC)
    WHERE is_deleted = false;
CREATE INDEX IF NOT EXISTS patrol_wo_assignee_created_idx
    ON patrol_workorder (assignee_id, created_at DESC, id DESC)
    WHERE is_deleted = false;
CREATE INDEX IF NOT EXISTS patrol_wo_created_idx
    ON patrol_workorder (created_at DESC, id DESC)
    WHERE is_deleted = false;
CREATE INDEX IF NOT EXISTS patrol_wo_open_created_idx
    ON patrol_workorder (created_at DESC, id DESC)
    WHERE is_deleted = false
      AND status IN ('pending', 'in_progress');
"""

REVERSE = """
DROP INDEX IF EXISTS patrol_wo_open_created_idx;
DROP INDEX IF EXISTS patrol_wo_created_idx;
DROP INDEX IF EXISTS patrol_wo_assignee_created_idx;
DROP INDEX IF EXISTS patrol_wo_site_status_created_idx;
"""


class Migration(migrations.Migration):
    dependencies = [("patrol", "0001_initial")]
    operations = [migrations.RunSQL(sql=FORWARD, reverse_sql=REVERSE)]
