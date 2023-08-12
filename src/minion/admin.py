from django.contrib import admin
from django.db.models import Max
from django.db.models.functions import Concat
from django.utils.safestring import mark_safe

from item.admin import RecipeAdmin, RecipeItemInline
from item.templatetags.item_tags import item_text
from util import html_utils
from util.admin_utils import link_to_admin_change_form
from util.color_utils import MinecraftColor
from util.misc_utils import format_num_str
from util.templatetags.html_tags import colored_text
from .models import (
    AutomatedShippingComponent, Minion, MinionFuelComponent, MinionItem, MinionItemConversion,
    MinionItemConversionInput, MinionItemType, MinionProductionItem, MinionSpeedBoosterComponent, MinionType,
    MinionUpgradeComponent,
)


class MinionProductionItemInline(admin.TabularInline):
    model = MinionProductionItem

    raw_id_fields = ['item']

    min_num = 1
    extra = 0


class MinionTypeAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'get_production_items', 'get_highest_minion_tier']
    search_fields = ['id', 'name', 'production_items__id', 'production_items__name']
    ordering = ['id']

    inlines = [MinionProductionItemInline]

    @admin.display(description="production items")
    def get_production_items(self, minion_type: MinionType):
        minion_production_items = minion_type.production_items_through.all()
        item_num_strings = [
            mark_safe(f"""
                {colored_text(format_num_str(production_item.num_items), MinecraftColor.GREEN.value)}
                {item_text(production_item.item, admin_link=True)}
            """)
            for production_item in minion_production_items
        ]
        return html_utils.block_join(item_num_strings, sep="<b>&bull;</b>")

    @admin.display(ordering='highest_minion_tier', description="highest minion tier")
    def get_highest_minion_tier(self, minion_type: MinionType):
        # noinspection PyUnresolvedReferences
        return minion_type.highest_minion_tier

    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .prefetch_related('production_items_through')
            .annotate(highest_minion_tier=Max('minions__tier'))  # Facilitates querying `highest_minion_tier`
        )


class MinionAdmin(admin.ModelAdmin):
    list_display = ['get_name', 'get_type', 'tier', 'cooldown_seconds', 'storage', 'get_item_ptr']
    list_filter = ['type', 'tier', 'storage', 'cooldown_seconds']
    search_fields = [
        'item_ptr__id',
        'type__id', 'type__name',
        'type__production_items__id',
        'type__production_items__name',
    ]
    ordering = ['type', 'tier']

    autocomplete_fields = ['type']
    raw_id_fields = ['item_ptr']

    @admin.display(ordering=Concat('type__name', 'tier'), description="name")
    def get_name(self, minion: Minion):
        return minion.name

    @admin.display(ordering='type__name', description="type")
    def get_type(self, minion: Minion):
        return link_to_admin_change_form(minion.type)

    @admin.display(ordering='item_ptr__name', description="item pointer")
    def get_item_ptr(self, minion: Minion):
        return item_text(minion.item_ptr, admin_link=True)

    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .select_related('type')
            .prefetch_related('item_ptr__tier')
        )


class MinionItemTypeAdmin(admin.ModelAdmin):
    pass


class MinionItemAdmin(admin.ModelAdmin):
    raw_id_fields = ['item_ptr']


class MinionItemConversionInputInline(RecipeItemInline):
    model = MinionItemConversionInput


class MinionItemConversionAdmin(RecipeAdmin):
    list_display = ['__str__', 'get_input_items', 'get_output_item', 'num_output_items', 'get_for_minion_item_type']
    list_filter = [
        ('for_minion_item_type', admin.RelatedOnlyFieldListFilter),
        *(
            filter for filter in RecipeAdmin.list_filter
            if filter != 'compacting'
        ),
    ]
    search_fields = RecipeAdmin.search_fields + [
        'for_minion_item_type__name',
    ]
    ordering = ['for_minion_item_type__name']
    list_editable = []

    inlines = [MinionItemConversionInputInline]

    @admin.display(ordering='for_minion_item_type__name', description="for minion item type")
    def get_for_minion_item_type(self, item_conversion: MinionItemConversion):
        return link_to_admin_change_form(item_conversion.for_minion_item_type)

    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .select_related('for_minion_item_type')
        )


class MinionSpeedBoosterComponentAdmin(admin.ModelAdmin):
    pass


class MinionFuelComponentAdmin(admin.ModelAdmin):
    pass


class AutomatedShippingComponentAdmin(admin.ModelAdmin):
    pass


class MinionUpgradeComponentAdmin(admin.ModelAdmin):
    pass


admin.site.register(MinionType, MinionTypeAdmin)
admin.site.register(Minion, MinionAdmin)
admin.site.register(MinionItemType, MinionItemTypeAdmin)
admin.site.register(MinionItem, MinionItemAdmin)
admin.site.register(MinionItemConversion, MinionItemConversionAdmin)
admin.site.register(MinionSpeedBoosterComponent, MinionSpeedBoosterComponentAdmin)
admin.site.register(MinionFuelComponent, MinionFuelComponentAdmin)
admin.site.register(AutomatedShippingComponent, AutomatedShippingComponentAdmin)
admin.site.register(MinionUpgradeComponent, MinionUpgradeComponentAdmin)
