import random
import time
from datetime import datetime, timedelta, timezone as dt_timezone

from django.core.management.base import BaseCommand
from django.db import connection, transaction

from patrol.models import Device, Inspector, Photo, Site, WorkOrder


SITE_NAMES = [
    "东城巡检站",
    "西城巡检站",
    "南湖巡检站",
    "北港巡检站",
    "高新巡检站",
    "临江巡检站",
    "经开区巡检站",
    "老城巡检站",
    "滨海巡检站",
    "空港巡检站",
    "新城巡检站",
    "山前巡检站",
]
REGIONS = ["华东", "华北", "华南", "西南"]
CATEGORIES = [
    "空调机组",
    "配电柜",
    "电梯",
    "消防泵",
    "给排水",
    "通风设备",
    "照明回路",
    "监控设备",
]
ACTIONS = [
    "例行巡检",
    "温度复测",
    "异响排查",
    "滤网清洁",
    "紧固检查",
    "绝缘检测",
    "润滑保养",
    "漏水排查",
]

BASE = datetime(2025, 1, 1, tzinfo=dt_timezone.utc)
SPAN_SECONDS = 365 * 86400


class Command(BaseCommand):
    help = (
        "Seed deterministic synthetic patrol data: 12 sites, 5000 devices, "
        "200 inspectors, 800000 work orders, 1200000 photos."
    )

    def add_arguments(self, parser):
        parser.add_argument("--orders", type=int, default=800000)
        parser.add_argument("--photos", type=int, default=1200000)
        parser.add_argument("--seed", type=int, default=20261227)
        parser.add_argument("--sites", type=int, default=12)
        parser.add_argument("--devices", type=int, default=5000)
        parser.add_argument("--inspectors", type=int, default=200)
        parser.add_argument("--force", action="store_true")

    def handle(self, *args, **options):
        orders = options["orders"]
        photos = options["photos"]
        seed = options["seed"]
        n_sites = options["sites"]
        n_devices = options["devices"]
        n_inspectors = options["inspectors"]
        if orders <= 0 or photos < 0:
            raise SystemExit("orders must be positive and photos must be non-negative")
        if n_sites < 1 or n_sites > len(SITE_NAMES):
            raise SystemExit(f"sites must be between 1 and {len(SITE_NAMES)}")
        if WorkOrder.objects.exists() and not options["force"]:
            self.stdout.write(
                "WorkOrder rows already exist; use --force to replace the dataset."
            )
            return

        started = time.perf_counter()
        if options["force"]:
            with connection.cursor() as cursor:
                cursor.execute(
                    "TRUNCATE patrol_photo, patrol_workorder, patrol_device, "
                    "patrol_inspector, patrol_site RESTART IDENTITY CASCADE"
                )

        rnd = random.Random(seed)
        with transaction.atomic():
            sites = Site.objects.bulk_create(
                [
                    Site(
                        code=f"S{index + 1:02d}",
                        name=SITE_NAMES[index],
                        region=REGIONS[index % len(REGIONS)],
                    )
                    for index in range(n_sites)
                ]
            )
            site_ids = [site.id for site in sites]

            devices = Device.objects.bulk_create(
                [
                    Device(
                        code=f"DEV-{index + 1:05d}",
                        name=f"{CATEGORIES[index % len(CATEGORIES)]} {index + 1:04d}",
                        category=CATEGORIES[index % len(CATEGORIES)],
                        site_id=site_ids[index % n_sites],
                    )
                    for index in range(n_devices)
                ]
            )
            device_ids_by_site = {site_id: [] for site_id in site_ids}
            for device in devices:
                device_ids_by_site[device.site_id].append(device.id)

            inspectors = Inspector.objects.bulk_create(
                [
                    Inspector(
                        employee_no=f"INS-{index + 1:04d}",
                        name=f"巡检员{index + 1:03d}",
                        site_id=site_ids[index % n_sites],
                    )
                    for index in range(n_inspectors)
                ]
            )
            inspector_ids_by_site = {site_id: [] for site_id in site_ids}
            for inspector in inspectors:
                inspector_ids_by_site[inspector.site_id].append(inspector.id)

            if options["verbosity"] >= 1:
                self.stdout.write(
                    f"copying {orders} work orders and {photos} photos ..."
                )
            with connection.cursor() as cursor:
                with cursor.copy(
                    "COPY patrol_workorder (id, title, description, status, "
                    "priority, created_at, updated_at, closed_at, is_deleted, "
                    "site_id, device_id, assignee_id) FROM STDIN"
                ) as copy:
                    for index in range(1, orders + 1):
                        site_index = (index - 1) % n_sites
                        site_id = site_ids[site_index]
                        device_id = rnd.choice(device_ids_by_site[site_id])
                        assignee_id = (
                            None
                            if rnd.random() < 0.05
                            else rnd.choice(inspector_ids_by_site[site_id])
                        )
                        roll = rnd.random()
                        if roll < 0.60:
                            status = WorkOrder.STATUS_DONE
                        elif roll < 0.75:
                            status = WorkOrder.STATUS_IN_PROGRESS
                        elif roll < 0.95:
                            status = WorkOrder.STATUS_PENDING
                        else:
                            status = WorkOrder.STATUS_CANCELLED
                        created_at = BASE + timedelta(
                            seconds=rnd.randrange(SPAN_SECONDS)
                        )
                        updated_at = created_at + timedelta(
                            seconds=rnd.randint(0, 3600)
                        )
                        closed_at = (
                            created_at + timedelta(hours=rnd.randint(1, 72))
                            if status == WorkOrder.STATUS_DONE
                            else None
                        )
                        priority = rnd.randint(1, 4)
                        is_deleted = rnd.random() < 0.03
                        action = rnd.choice(ACTIONS)
                        title = f"工单{index:06d} {action}"
                        description = (
                            f"站点 {site_id} 设备 {device_id} 的{action}"
                            f"（优先级 {priority}）。"
                        )
                        copy.write_row(
                            (
                                index,
                                title,
                                description,
                                status,
                                priority,
                                created_at,
                                updated_at,
                                closed_at,
                                is_deleted,
                                site_id,
                                device_id,
                                assignee_id,
                            )
                        )

                if photos:
                    with cursor.copy(
                        "COPY patrol_photo (id, work_order_id, path, taken_at) "
                        "FROM STDIN"
                    ) as copy:
                        for index in range(1, photos + 1):
                            work_order_id = ((index - 1) % orders) + 1
                            taken_at = BASE + timedelta(
                                seconds=rnd.randrange(SPAN_SECONDS)
                            )
                            copy.write_row(
                                (
                                    index,
                                    work_order_id,
                                    f"https://photos.invalid/"
                                    f"{work_order_id:06d}/{index:07d}.jpg",
                                    taken_at,
                                )
                            )

                cursor.execute(
                    "SELECT setval(pg_get_serial_sequence('patrol_workorder','id'), "
                    "COALESCE(MAX(id), 1), true) FROM patrol_workorder"
                )
                cursor.execute(
                    "SELECT setval(pg_get_serial_sequence('patrol_photo','id'), "
                    "COALESCE(MAX(id), 1), true) FROM patrol_photo"
                )

        elapsed = time.perf_counter() - started
        if options["verbosity"] >= 1:
            self.stdout.write(
                self.style.SUCCESS(
                    f"seeded {orders} work orders and {photos} photos "
                    f"with seed={seed} in {elapsed:.1f}s"
                )
            )
