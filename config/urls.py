"""POLARGRID URL Configuration — config/urls.py"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import RedirectView
from energy.views import health_check, landing_page

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls', namespace='accounts')),
    path('stations/', include('stations.urls', namespace='stations')),
    path('energy/', include('energy.urls', namespace='energy')),
    path('forecasting/', include('forecasting.urls', namespace='forecasting')),
    path('alerts/', include('alerts.urls', namespace='alerts')),
    # Health check endpoint (no auth required)
    path('health/', health_check),
    # Direct dashboard convenience routes
    path('admin-dashboard/', RedirectView.as_view(url='/energy/admin-dashboard/', permanent=False)),
    path('operator-dashboard/', RedirectView.as_view(url='/energy/operator/', permanent=False)),
    path('researcher-dashboard/', RedirectView.as_view(url='/energy/researcher/', permanent=False)),
    # Public modern landing page
    path('', landing_page, name='landing'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# Admin site customisation
admin.site.site_header = 'POLARGRID Administration'
admin.site.site_title = 'POLARGRID'
admin.site.index_title = 'AI-Driven Energy Management for Polar Research Stations'
