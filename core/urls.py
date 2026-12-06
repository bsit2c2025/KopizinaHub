from django.urls import path

from core.views import home, privacy, terms

app_name = "core"

urlpatterns = [
    path("", home, name="home"),
    path("terms/", terms, name="terms"),
    path("privacy/", privacy, name="privacy"),
]
