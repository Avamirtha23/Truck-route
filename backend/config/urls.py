from django.urls import path
from routes.views import routes_api
urlpatterns = [path("api/routes/", routes_api, name="routes-api")]
