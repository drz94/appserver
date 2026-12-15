
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/',                  admin.site.urls),
    path('',                        include('main.urls')),
    path('configuration_manager/',  include('configuration_manager.urls')),
    path('report_viewer/',          include('report_viewer.urls')),
    path('calculate_file/',         include('calculate_file.urls')),
    path('production/',             include('production.urls')),
    path('passport_manager/',       include('passport_manager.urls')),
    path('guidebook/',              include('guidebook.urls')),
] 
if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
