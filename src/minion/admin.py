from typing import override

from django.contrib import admin
from django.db.models import Count, Max, Min
from django.db.models.functions import Concat
from django.utils.safestring import SafeString, mark_safe
from simple_history.admin import SimpleHistoryAdmin

from item.admin import ItemConversionBaseAdmin, RecipeItemInline
from item.models import Item
from item.templatetags.item_tags import item_text, num_items_text
from util import html_utils
from util.admin_utils import link_to_admin_change_form
from util.misc_utils import standard_format_number
from .models import (
    AutomatedShippingComponent, Minion, MinionConsumableComponent, MinionFuelComponent, MinionItem, MinionItemComponent,
    MinionItemConversion, MinionItemConversionInput, MinionItemType, MinionProductionItem, MinionSpeedBoosterComponent,
    MinionStorageComponent, MinionType, MinionUpgradeComponent,
)


class MinionProductionItemInline(admin.TabularInline):
    model = MinionProductionItem

    raw_id_fields = ['item']

    min_num = 1
    extra = 0


class MinionTypeAdmin(SimpleHistoryAdmin):
    list_display = ['pk', 'name', 'get_production_items', 'get_cooldown', 'get_storage', 'get_max_minion_tier']
    search_fields = ['pk', 'name', 'production_items__id', 'production_items__name']
    ordering = ['pk']

    inlines = [MinionProductionItemInline]

    @admin.display(description="production items")
    def get_production_items(self, minion_type: MinionType) -> SafeString:
        item_num_strings = []
        minion_production_items = minion_type.production_items_through.all()
        for production_item in minion_production_items:
            text = item_text(production_item.item, popup_link=False)
            item_html = link_to_admin_change_form(production_item.item, text=text)
            item_num_strings.append(
                num_items_text(production_item.num_items, production_item.item, item_html=item_html)
            )
        return html_utils.block_join(item_num_strings, sep="<b>&bull;</b>")

    @admin.display(ordering='max_cooldown', description=Minion._meta.get_field('cooldown_seconds').verbose_name)
    def get_cooldown(self, minion_type: MinionType) -> str:
        # noinspection PyUnresolvedReferences
        return f"{minion_type.max_cooldown}s→{minion_type.min_cooldown}s"

    @admin.display(ordering='min_storage', description=Minion._meta.get_field('storage').verbose_name)
    def get_storage(self, minion_type: MinionType) -> str:
        # noinspection PyUnresolvedReferences
        return f"{minion_type.min_storage}→{minion_type.max_storage}"

    @admin.display(ordering='max_minion_tier', description="highest minion tier")
    def get_max_minion_tier(self, minion_type: MinionType) -> int:
        # noinspection PyUnresolvedReferences
        return minion_type.max_minion_tier

    @override
    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .prefetch_related('production_items_through')
            .annotate(min_cooldown=Min('minions__cooldown_seconds'))
            .annotate(max_cooldown=Max('minions__cooldown_seconds'))
            .annotate(min_storage=Min('minions__storage'))
            .annotate(max_storage=Max('minions__storage'))
            .annotate(max_minion_tier=Max('minions__tier'))
        )


class MinionAdmin(SimpleHistoryAdmin):
    list_display = [
        'get_name', 'get_type', 'tier', 'get_cooldown_seconds', 'get_harvests_per_minute', 'storage', 'get_item_ptr',
    ]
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

    @admin.display(ordering=Concat('type__name', 'tier'),
                   description=Minion._meta.get_field('storage').verbose_name)
    def get_name(self, minion: Minion) -> str:
        return minion.name

    @admin.display(ordering='type__name', description=Minion._meta.get_field('type').verbose_name)
    def get_type(self, minion: Minion) -> SafeString:
        return link_to_admin_change_form(minion.type)

    @admin.display(ordering='cooldown_seconds', description=Minion._meta.get_field('cooldown_seconds').verbose_name)
    def get_cooldown_seconds(self, minion: Minion) -> str:
        return minion.cooldown_display

    @admin.display(ordering='-cooldown_seconds', description="harvests per minute")
    def get_harvests_per_minute(self, minion: Minion) -> str:
        return standard_format_number(60 * minion.harvests_per_second)

    @admin.display(ordering='item_ptr__name', description=Minion._meta.get_field('item_ptr').verbose_name)
    def get_item_ptr(self, minion: Minion) -> SafeString:
        text = item_text(minion.item_ptr, popup_link=False)
        return link_to_admin_change_form(minion.item_ptr, text=text)

    @override
    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .select_related('type')
            .prefetch_related('item_ptr__tier')
        )


class MinionItemTypeAdmin(SimpleHistoryAdmin):
    list_display = [
        'name', 'get_only_used_by', 'max_simultaneously_present', 'requires_presence',
        'get_num_minion_items', 'get_num_minion_item_conversions',
    ]
    list_filter = [
        'max_simultaneously_present', 'requires_presence',
        ('only_used_by', admin.RelatedOnlyFieldListFilter),
    ]
    search_fields = ['name', 'only_used_by__id', 'only_used_by__name']
    ordering = ['name']

    filter_horizontal = ['only_used_by']

    @admin.display(description=MinionItemType._meta.get_field('only_used_by').verbose_name)
    def get_only_used_by(self, item_type: MinionItemType) -> SafeString:
        minion_type_links = [
            link_to_admin_change_form(minion_type)
            for minion_type in item_type.only_used_by.all()
        ]
        return html_utils.block_join(minion_type_links, sep="<b>&bull;</b>") or None

    @admin.display(ordering='minion_item_count', description="number of minion items")
    def get_num_minion_items(self, item_type: MinionItemType) -> int:
        # noinspection PyUnresolvedReferences
        return item_type.minion_item_count

    @admin.display(ordering='item_conversion_count', description="number of minion item conversions")
    def get_num_minion_item_conversions(self, item_type: MinionItemType) -> int:
        # noinspection PyUnresolvedReferences
        return item_type.item_conversion_count

    @override
    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .annotate(minion_item_count=Count('minion_items'))
            .annotate(item_conversion_count=Count('item_conversions'))
        )


class MinionItemAdmin(SimpleHistoryAdmin):
    list_display = [
        'get_pk', 'get_item_ptr', 'get_types',
        'get_only_used_by', 'get_shared_by_all_minions', 'get_max_simultaneously_present', 'get_requires_presence',
    ]
    list_filter = ['types']
    search_fields = [
        'item_ptr__pk', 'item_ptr__name',
        'types__name',
        'types__only_used_by__id', 'types__only_used_by__name',
    ]
    ordering = ['item_ptr__pk']

    raw_id_fields = ['item_ptr']
    filter_horizontal = ['types']

    @admin.display(ordering='item_ptr__pk', description=Item._meta.pk.verbose_name)
    def get_pk(self, minion_item: MinionItem) -> str:
        return minion_item.item_ptr.pk

    @admin.display(ordering='item_ptr__name', description=MinionItem._meta.get_field('item_ptr').verbose_name)
    def get_item_ptr(self, minion_item: MinionItem) -> SafeString:
        text = item_text(minion_item.item_ptr, popup_link=False)
        return link_to_admin_change_form(minion_item.item_ptr, text=text)

    @admin.display(description=MinionItem._meta.get_field('types').verbose_name)
    def get_types(self, minion_item: MinionItem) -> SafeString:
        item_type_links = [
            link_to_admin_change_form(item_type)
            for item_type in minion_item.types.all()
        ]
        return html_utils.block_join(item_type_links, sep="<b>&bull;</b>") or None

    @admin.display(description=MinionItemType._meta.get_field('only_used_by').verbose_name)
    def get_only_used_by(self, minion_item: MinionItem) -> SafeString:
        minion_type_links = [
            link_to_admin_change_form(minion_type)
            for minion_type in minion_item.only_used_by
        ]
        return html_utils.block_join(minion_type_links, sep="<b>&bull;</b>") or mark_safe("<i>All minion types</i>")

    @admin.display(boolean=True, description=MinionItemType._meta.get_field('shared_by_all_minions').verbose_name)
    def get_shared_by_all_minions(self, minion_item: MinionItem) -> bool:
        return minion_item.shared_by_all_minions

    @admin.display(description=MinionItemType._meta.get_field('max_simultaneously_present').verbose_name)
    def get_max_simultaneously_present(self, minion_item: MinionItem) -> int:
        return minion_item.max_simultaneously_present

    @admin.display(boolean=True, description=MinionItemType._meta.get_field('requires_presence').verbose_name)
    def get_requires_presence(self, minion_item: MinionItem) -> bool:
        return minion_item.requires_presence

    @override
    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .select_related('item_ptr__tier')
            .prefetch_related('types__only_used_by')
        )


class MinionItemConversionInputInline(RecipeItemInline):
    model = MinionItemConversionInput

    min_num = 0


class MinionItemConversionAdmin(ItemConversionBaseAdmin):
    list_display = ItemConversionBaseAdmin.list_display + ['get_for_minion_item_type']
    list_filter = [
        ('for_minion_item_type', admin.RelatedOnlyFieldListFilter),
        *ItemConversionBaseAdmin.list_filter,
    ]
    search_fields = ItemConversionBaseAdmin.search_fields + [
        'for_minion_item_type__name',
    ]
    ordering = ['for_minion_item_type__name', 'output_item']

    autocomplete_fields = ['for_minion_item_type']
    inlines = [MinionItemConversionInputInline]

    @admin.display(ordering='for_minion_item_type__name',
                   description=MinionItemConversion._meta.get_field('for_minion_item_type').verbose_name)
    def get_for_minion_item_type(self, item_conversion: MinionItemConversion) -> SafeString:
        return link_to_admin_change_form(item_conversion.for_minion_item_type)

    @override
    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .select_related('for_minion_item_type')
        )


class MinionItemComponentAdmin(SimpleHistoryAdmin):
    list_display = ['get_id', 'get_item_ptr']
    list_filter = ['item_ptr__types']
    search_fields = [f'item_ptr__{field}' for field in MinionItemAdmin.search_fields]
    ordering = ['item_ptr__pk']
    list_select_related = ['item_ptr__item_ptr__tier']

    raw_id_fields = ['item_ptr']

    @admin.display(ordering='item_ptr__pk', description=Item._meta.pk.verbose_name)
    def get_id(self, item_component: MinionItemComponent) -> str:
        return item_component.item_ptr.pk

    @admin.display(ordering='item_ptr__item_ptr__name', description="minion item pointer")
    def get_item_ptr(self, item_component: MinionItemComponent) -> SafeString:
        text = item_text(item_component.item_ptr.item_ptr, popup_link=False)
        return link_to_admin_change_form(item_component.item_ptr, text=text)


class MinionSpeedBoosterComponentAdmin(MinionItemComponentAdmin):
    list_display = MinionItemComponentAdmin.list_display + ['get_boost_percentage']
    ordering = ['boost_percentage']

    @admin.display(ordering='boost_percentage',
                   description=MinionSpeedBoosterComponent._meta.get_field('boost_percentage').verbose_name)
    def get_boost_percentage(self, speed_booster: MinionSpeedBoosterComponent) -> str:
        return speed_booster.boost_percentage_display


class MinionConsumableComponentAdmin(MinionItemComponentAdmin):
    list_display = MinionItemComponentAdmin.list_display + ['get_duration']
    ordering = ['duration_seconds']

    @admin.display(ordering='duration_seconds',
                   description=MinionConsumableComponent._meta.get_field('duration_seconds').verbose_name)
    def get_duration(self, consumable: MinionConsumableComponent) -> str:
        return consumable.duration_display


class MinionFuelComponentAdmin(MinionItemComponentAdmin):
    list_display = MinionItemComponentAdmin.list_display + [
        'get_duration', 'get_consumable', 'get_boost_percentage', 'get_speed_booster',
    ]
    search_fields = MinionItemComponentAdmin.search_fields + [
        f'speed_booster__item_ptr__{field}' for field in MinionItemAdmin.search_fields
    ]
    ordering = ['speed_booster__boost_percentage']
    list_select_related = MinionItemComponentAdmin.list_select_related + [
        'consumable__item_ptr__item_ptr__tier',
        'speed_booster__item_ptr__item_ptr__tier',
    ]

    raw_id_fields = MinionItemComponentAdmin.raw_id_fields + ['consumable', 'speed_booster']

    @admin.display(ordering='consumable__duration_seconds',
                   description=MinionConsumableComponent._meta.get_field('duration_seconds').verbose_name)
    def get_duration(self, fuel: MinionFuelComponent) -> str:
        return fuel.duration_display

    @admin.display(ordering='consumable__item_ptr__item_ptr__name',
                   description=MinionFuelComponent._meta.get_field('consumable').verbose_name)
    def get_consumable(self, fuel: MinionFuelComponent) -> SafeString | None:
        if fuel.is_duration_infinite:
            return None
        text = item_text(fuel.consumable.item_ptr.item_ptr, popup_link=False)
        return link_to_admin_change_form(fuel.consumable, text=text)

    @admin.display(ordering='speed_booster__boost_percentage',
                   description=MinionSpeedBoosterComponent._meta.get_field('boost_percentage').verbose_name)
    def get_boost_percentage(self, fuel: MinionFuelComponent) -> str:
        return fuel.speed_booster.boost_percentage_display

    @admin.display(ordering='speed_booster__item_ptr__item_ptr__name',
                   description=MinionFuelComponent._meta.get_field('speed_booster').verbose_name)
    def get_speed_booster(self, fuel: MinionFuelComponent) -> SafeString:
        text = item_text(fuel.speed_booster.item_ptr.item_ptr, popup_link=False)
        return link_to_admin_change_form(fuel.speed_booster, text=text)


class AutomatedShippingComponentAdmin(MinionItemComponentAdmin):
    ordering = ['npc_sell_price_percentage']
    list_display = MinionItemComponentAdmin.list_display + ['get_npc_sell_price_percentage']

    @admin.display(ordering='npc_sell_price_percentage',
                   description=AutomatedShippingComponent._meta.get_field('npc_sell_price_percentage').verbose_name)
    def get_npc_sell_price_percentage(self, automated_shipping: AutomatedShippingComponent) -> str:
        return automated_shipping.npc_sell_price_percentage_display


class MinionUpgradeComponentAdmin(MinionItemComponentAdmin):
    pass


class MinionStorageComponentAdmin(MinionItemComponentAdmin):
    list_display = MinionItemComponentAdmin.list_display + ['slots']
    ordering = ['slots']


# noinspection DuplicatedCode
admin.site.register(MinionType, MinionTypeAdmin)
admin.site.register(Minion, MinionAdmin)
admin.site.register(MinionItemType, MinionItemTypeAdmin)
admin.site.register(MinionItem, MinionItemAdmin)
admin.site.register(MinionItemConversion, MinionItemConversionAdmin)
admin.site.register(MinionSpeedBoosterComponent, MinionSpeedBoosterComponentAdmin)
admin.site.register(MinionConsumableComponent, MinionConsumableComponentAdmin)
admin.site.register(MinionFuelComponent, MinionFuelComponentAdmin)
admin.site.register(AutomatedShippingComponent, AutomatedShippingComponentAdmin)
admin.site.register(MinionUpgradeComponent, MinionUpgradeComponentAdmin)
admin.site.register(MinionStorageComponent, MinionStorageComponentAdmin)
