from django.urls import path
from . import views
from pages.views import page_not_found, csrf_failure, server_error
from django.conf.urls import handler404, handler403, handler500

app_name = 'pages'

urlpatterns = [
    path('about/', views.AboutPage.as_view(), name='about'),
    path('rules/', views.RulesPage.as_view(), name='rules'),
]