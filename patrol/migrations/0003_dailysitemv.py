import django.db.models.deletion
from django.db import migrations, models


FORWARD = """
CREATE MATERIALIZED VIEW patrol_daily_site_mv AS
SELECT (w.created_at AT TIME ZONE 'UTC')::date AS day, w.site_id,
       COUNT(DISTINCT w.id) AS orders,
       COUNT(DISTINCT w.id) FILTER (WHERE w.status = 'done') AS completed,
       COUNT(DISTINCT w.id) FILTER
           (WHERE w.status IN ('pending', 'in_progress')) AS pending,
       COUNT(p.id) AS photos
FROM patrol_workorder w
LEFT JOIN patrol_photo p ON p.work_order_id = w.id
WHERE w.is_deleted = false
GROUP BY 1, w.site_id;
CREATE UNIQUE INDEX patrol_daily_site_mv_day_site_idx
    ON patrol_daily_site_mv (day, site_id);
"""

REVERSE = "DROP MATERIALIZED VIEW IF EXISTS patrol_daily_site_mv;"


class Migration(migrations.Migration):
    dependencies = [("patrol", "0002_performance_indexes")]
    operations = [
        migrations.CreateModel(
            name="DailySiteMV",
            fields=[
                (
                    "day",
                    models.DateField(primary_key=True, serialize=False),
                ),
                (
                    "site",
                    models.ForeignKey(
                        db_column="site_id",
                        db_constraint=False,
                        on_delete=django.db.models.deletion.DO_NOTHING,
                        related_name="daily_mv",
                        to="patrol.site",
                    ),
                ),
                ("orders", models.IntegerField()),
                ("completed", models.IntegerField()),
                ("pending", models.IntegerField()),
                ("photos", models.IntegerField()),
            ],
            options={
                "db_table": "patrol_daily_site_mv",
                "managed": False,
                "ordering": ["day", "site_id"],
            },
        ),
        migrations.RunSQL(sql=FORWARD, reverse_sql=REVERSE),
    ]
