from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.db.models import Max, Min

from patrol import summary
from patrol.models import WorkOrder


class Command(BaseCommand):
    help = "Refresh the daily/site work-order materialized view."

    def add_arguments(self, parser):
        parser.add_argument("--start", default=None, help="YYYY-MM-DD (inclusive)")
        parser.add_argument("--end", default=None, help="YYYY-MM-DD (inclusive)")
        parser.add_argument("--site", type=int, default=None)
        parser.add_argument(
            "--backfill",
            action="store_true",
            help="Only insert day/site pairs that have no summary row.",
        )

    def handle(self, *args, **options):
        start_raw = options["start"]
        end_raw = options["end"]
        start = None
        end = None
        try:
            if start_raw:
                start = date.fromisoformat(start_raw)
            if end_raw:
                end = date.fromisoformat(end_raw)
        except ValueError as exc:
            raise CommandError("start and end must be YYYY-MM-DD dates") from exc
        if start is None or end is None:
            bounds = WorkOrder.objects.aggregate(
                min_created=Min("created_at"), max_created=Max("created_at")
            )
            if not bounds["min_created"] or not bounds["max_created"]:
                raise CommandError("no work orders are available")
            if start is None:
                start = bounds["min_created"].date()
            if end is None:
                end = bounds["max_created"].date()
        if start > end:
            raise CommandError("start must not be after end")
        written = summary.refresh_summary(
            start,
            end,
            site_id=options["site"],
            backfill=options["backfill"],
        )
        if options["verbosity"] >= 1:
            self.stdout.write(
                self.style.SUCCESS(
                    f"daily/site materialized view refreshed; rows={written} "
                    f"({start}..{end}, site={options['site']}, "
                    f"backfill={options['backfill']})"
                )
            )
