from django.db import models


class Site(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=120)
    region = models.CharField(max_length=40)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.code} {self.name}"


class Inspector(models.Model):
    employee_no = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=80)
    site = models.ForeignKey(Site, on_delete=models.PROTECT, related_name="inspectors")

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.employee_no} {self.name}"


class Device(models.Model):
    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=40)
    site = models.ForeignKey(Site, on_delete=models.PROTECT, related_name="devices")

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.code} {self.name}"


class WorkOrder(models.Model):
    STATUS_PENDING = "pending"
    STATUS_IN_PROGRESS = "in_progress"
    STATUS_DONE = "done"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_PENDING, "待处理"),
        (STATUS_IN_PROGRESS, "进行中"),
        (STATUS_DONE, "已完成"),
        (STATUS_CANCELLED, "已取消"),
    ]

    title = models.CharField(max_length=160)
    description = models.TextField(blank=True, default="")
    status = models.CharField(max_length=16, choices=STATUS_CHOICES)
    priority = models.PositiveSmallIntegerField(default=2)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()
    closed_at = models.DateTimeField(null=True, blank=True)
    is_deleted = models.BooleanField(default=False)
    site = models.ForeignKey(Site, on_delete=models.PROTECT, related_name="work_orders")
    device = models.ForeignKey(
        Device, on_delete=models.PROTECT, related_name="work_orders"
    )
    assignee = models.ForeignKey(
        Inspector,
        on_delete=models.PROTECT,
        related_name="work_orders",
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"#{self.pk} {self.title}"


class Photo(models.Model):
    work_order = models.ForeignKey(
        WorkOrder, on_delete=models.CASCADE, related_name="photos"
    )
    path = models.CharField(max_length=200)
    taken_at = models.DateTimeField()

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.path


class DailySiteMV(models.Model):
    """Read-only mirror of the patrol_daily_site_mv materialized view."""

    day = models.DateField(primary_key=True)
    site = models.ForeignKey(
        Site,
        on_delete=models.DO_NOTHING,
        db_column="site_id",
        related_name="daily_mv",
        db_constraint=False,
    )
    orders = models.IntegerField()
    completed = models.IntegerField()
    pending = models.IntegerField()
    photos = models.IntegerField()

    class Meta:
        managed = False
        db_table = "patrol_daily_site_mv"
        ordering = ["day", "site_id"]
