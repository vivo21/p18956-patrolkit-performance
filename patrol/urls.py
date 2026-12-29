from django.urls import path

from . import views


urlpatterns = [
    path("", views.home, name="home"),
    path("workorders/", views.workorder_list_page, name="workorder-list"),
    path("api/workorders/", views.workorder_list_api, name="api-workorder-list"),
    path("dashboard/", views.dashboard_page, name="dashboard"),
    path("api/dashboard/", views.dashboard_api, name="api-dashboard"),
    path("export/", views.export_orders, name="export"),
]
