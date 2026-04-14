from django.urls import path

from . import views

urlpatterns = [
    path("auth/register", views.register),
    path("auth/login", views.login),
    path("auth/me", views.me),
    path("services/discover", views.discover_services),
    path("bookings", views.create_booking),
    path("bookings/<int:booking_id>", views.booking_detail),
    path("bookings/<int:booking_id>/status", views.set_booking_status),
    path("vendor/services", views.create_service),
    path("vendor/services/list", views.list_vendor_services),
]
