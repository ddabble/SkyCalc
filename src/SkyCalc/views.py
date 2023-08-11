from django.views.generic import TemplateView

from item.views import UpdateItemsFromHypixelAPIView, UpdateItemsFromWikiView


class IndexView(TemplateView):
    template_name = 'SkyCalc/index.html'
    extra_context = {
        'page_title': "Home",
    }

    def get_context_data(self, **kwargs):
        return super().get_context_data(**{
            'user_can_update_items_from_hypixel': UpdateItemsFromHypixelAPIView.user_has_permission(self.request.user),
            'user_can_update_items_from_wiki': UpdateItemsFromWikiView.user_has_permission(self.request.user),
            **kwargs,
        })
