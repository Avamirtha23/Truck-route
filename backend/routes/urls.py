
from django.urls import path
from .views import routes_api

urlpatterns = [
    path("routes/", routes_api, name="routes_api"),
]
