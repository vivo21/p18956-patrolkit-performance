from django.contrib import admin

from .models import Device, Inspector, Photo, Site, WorkOrder


admin.site.register(Site)
admin.site.register(Inspector)
admin.site.register(Device)
admin.site.register(WorkOrder)
admin.site.register(Photo)
