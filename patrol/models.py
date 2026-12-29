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


class DailySiteSummary(models.Model):
    day = models.DateField()
    site = models.ForeignKey(
        Site, on_delete=models.CASCADE, related_name="daily_summaries"
    )
    orders = models.IntegerField(default=0)
    completed = models.IntegerField(default=0)
    pending = models.IntegerField(default=0)
    photos = models.IntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["day", "site_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["day", "site"], name="uniq_daily_site_summary"
            )
        ]
        indexes = [models.Index(fields=["day"], name="patrol_daily_day_idx")]
