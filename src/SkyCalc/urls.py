from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView

from . import views


caches_urlpatterns = [
    path("bazaar/update/", views.UpdateBazaarCacheView.as_view(), name='update_bazaar_cache'),
]

urlpatterns = [
    path("robots.txt", TemplateView.as_view(template_name='SkyCalc/robots.txt', content_type='text/plain')),

    *static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT),  # For development only; Nginx is used in production

    path("", views.IndexView.as_view(), name='index'),

    path("caches/", include(caches_urlpatterns)),
    path("calculators/", include('calc.urls')),
    path("items/", include('item.urls')),
    path("minions/", include('minion.urls')),

    path("admin/", admin.site.urls),
]

if settings.USE_DEBUG_TOOLBAR:
    urlpatterns += [
        path("__debug__/", include('debug_toolbar.urls')),
    ]
