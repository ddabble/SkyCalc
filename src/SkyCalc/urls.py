from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path


urlpatterns = [
    *static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT),  # For development only; Nginx is used in production

    path("admin/", admin.site.urls),
]

if settings.USE_DEBUG_TOOLBAR:
    urlpatterns += [
        path("__debug__/", include('debug_toolbar.urls')),
    ]
