from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('django-admin/', admin.site.urls),
    path('api/auth/', include('accounts.urls')),
    path('api/superadmin/', include('accounts.superadmin_urls')),
    path('api/', include('credits.urls')),
]
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('django-admin/', admin.site.urls),
    path('api/auth/', include('accounts.urls')),
    path('api/superadmin/', include('accounts.superadmin_urls')),
    path('api/', include('credits.urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)