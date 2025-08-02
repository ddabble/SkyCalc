import json
from typing import override

from django.contrib import admin
from django.db.models import Count, Max
from django.utils.html import format_html
from django.utils.safestring import SafeString, mark_safe
from simple_history.admin import SimpleHistoryAdmin

from minion.models import MinionItem
from util import html_utils
from util.admin_utils import link_to_admin_change_form, list_filter_factory
from util.datetime_utils import long_datetime_format
from util.material_utils import skull_skin_dict_from_material
from util.misc_utils import get_attrs, standard_format_number
from util.templatetags.html_tags import colored_text, pre_tag
from .forms import ItemForm
from .models import (
    CompostableComponent, ForgeRecipe, ForgeRecipeItem, Item, ItemCategory, ItemConversionBase,
    ItemConversionThroughBase, ItemTier, Material, Recipe, RecipeItem,
)
from .templatetags.item_tags import item_text, num_items_text, tier_colored_text


class ItemTierAdmin(admin.ModelAdmin):
    list_display = ['get_name', 'value', 'get_color_code', 'get_num_items']
    ordering = ['value']

    @admin.display(ordering='name', description=ItemTier._meta.get_field('name').verbose_name)
    def get_name(self, item_tier: ItemTier) -> SafeString:
        return tier_colored_text(item_tier.name, item_tier)

    @admin.display(ordering='color_code', description=ItemTier._meta.get_field('color_code').verbose_name)
    def get_color_code(self, item_tier: ItemTier) -> SafeString:
        text = mark_safe(f"<b>{item_tier.color_code_display}</b>")
        return tier_colored_text(text, item_tier)

    @admin.display(ordering='item_count', description="number of items")
    def get_num_items(self, item_tier: ItemTier) -> int:
        # noinspection PyUnresolvedReferences
        return item_tier.item_count

    @override
    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .annotate(item_count=Count('items'))
        )


class ItemCategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'get_num_items']
    ordering = ['name']

    @admin.display(ordering='item_count', description="number of items")
    def get_num_items(self, item_category: ItemCategory) -> int:
        # noinspection PyUnresolvedReferences
        return item_category.item_count

    @override
    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .annotate(item_count=Count('items'))
        )


class MaterialAdmin(SimpleHistoryAdmin):
    list_display = [
        'base_material_id', 'glowing', 'get_color_code', 'get_skull_skin',
        'get_img__changelist', 'get_num_items',
    ]
    list_filter = [
        'glowing',
        list_filter_factory(
            "has color code", 'has_color_code',
            lambda qs, yes_filter: qs.has_color_code() if yes_filter else qs.has_no_color_code(),
        ),
        list_filter_factory(
            "has skull skin", 'has_skull_skin',
            lambda qs, yes_filter: qs.has_skull_skin() if yes_filter else qs.has_non_skull_skin(),
        ),
    ]
    search_fields = ['base_material_id', 'color_code', 'skull_skin']
    ordering = ['base_material_id']

    fieldsets = [
        (None, {
            'fields': [
                'base_material_id', 'glowing', 'color_code', 'skull_skin',
                'get_img__form',
            ],
        }),
    ]
    readonly_fields = ['get_img__form']

    @admin.display(ordering='color_code', description=Material._meta.get_field('color_code').verbose_name)
    def get_color_code(self, material: Material) -> SafeString | None:
        if not material.color_code:
            return None

        text = mark_safe(f"<b>{material.color_code_display}</b>")
        return colored_text(text, material.color_code_display)

    @admin.display(ordering='skull_skin', description=Material._meta.get_field('skull_skin').verbose_name)
    def get_skull_skin(self, material: Material) -> SafeString | None:
        if not material.skull_skin:
            return None

        skull_skin_dict = skull_skin_dict_from_material(material)
        prettified_skull_skin_json = json.dumps(skull_skin_dict, indent=4, ensure_ascii=False)
        return format_html("""<details>
            <summary>Decoded skull skin JSON</summary>
            <pre style="max-width: 25em; white-space: pre-wrap; word-wrap: break-word;">{}</pre>
        </details>""", prettified_skull_skin_json)

    @admin.display(ordering='item_count', description="number of items")
    def get_num_items(self, material: Material) -> int:
        # noinspection PyUnresolvedReferences
        return material.item_count

    @admin.display(description="rendered image")
    def get_img__changelist(self, material: Material) -> SafeString:
        return self.get_img(material, extra_attrs='width="64"')

    @admin.display(description="rendered image")
    def get_img__form(self, material: Material) -> SafeString:
        return self.get_img(material)

    @override
    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .annotate(item_count=Count('items'))
        )

    @staticmethod
    def get_img(material: Material, *, extra_attrs: str = "") -> SafeString:
        if not material.image_url:
            return mark_safe("<i>No image URL found.</i>")
        return mark_safe(f"""
            <img src="{material.image_url}" alt="A rendered image of this material." {extra_attrs}/>
        """)


class ItemAdmin(SimpleHistoryAdmin):
    list_display = [
        'pk', 'get_name', 'get_tier', 'get_category', 'get_material', 'get_related_objects',
        'npc_sell_price', 'get_extra_data', 'get_last_modified',
    ]
    list_filter = [
        'tier', 'category',
        list_filter_factory(
            "has extra data", 'has_extra_data',
            lambda qs, yes_filter: qs.has_extra_data() if yes_filter else qs.has_no_extra_data(),
        ),
        list_filter_factory(
            "NPC sellable", 'npc_sellable',
            lambda qs, yes_filter: qs.npc_sellable() if yes_filter else qs.filter(npc_sell_price=None),
        ),
        list_filter_factory(
            "has skull material", 'has_skull_material',
            lambda qs, yes_filter: (qs.filter(
                material__in=Material.objects.has_skull_skin() if yes_filter
                else Material.objects.has_non_skull_skin()
            )),
        ),
    ]
    search_fields = ['pk', 'name', 'material__base_material_id', 'material__skull_skin', 'extra_data']
    ordering = ['pk']

    form = ItemForm
    fieldsets = [
        (None, {
            'fields': [
                'id', 'name', 'tier', 'category', 'material',
                'get_material_img',
                'npc_sell_price', 'extra_data',
            ],
        }),
    ]
    raw_id_fields = ['material']
    readonly_fields = ['get_material_img']

    @admin.display(ordering='name', description=Item._meta.get_field('name').verbose_name)
    def get_name(self, item: Item) -> SafeString:
        return item_text(item, popup_link=False)

    @admin.display(ordering='tier__value', description=Item._meta.get_field('tier').verbose_name)
    def get_tier(self, item: Item) -> SafeString:
        return link_to_admin_change_form(item.tier, text=tier_colored_text(item.tier, item.tier))

    @admin.display(ordering='category__name', description=Item._meta.get_field('category').verbose_name)
    def get_category(self, item: Item) -> SafeString:
        return link_to_admin_change_form(item.category) if item.category else None

    @admin.display(description=Item._meta.get_field('material').verbose_name)
    def get_material(self, item: Item) -> SafeString:
        admin_link = link_to_admin_change_form(item.material)
        if not item.material.image_url:
            return admin_link
        return format_html(f"""
            <img src="{item.material.image_url}" alt="Image of {{}}." width="64" style="display: block;"/>
            {admin_link}
        """, item.name)

    @admin.display(description="related objects")
    def get_related_objects(self, item: Item) -> SafeString:
        related_objects = list(get_attrs(item, [
            'minion', 'minion_item',
            *(f'minion_item.{field}' for field in MinionItem.RELATED_FIELDS),
        ], none_if_error=True))

        obj_strings = [
            link_to_admin_change_form(obj)
            for obj in related_objects if obj
        ]
        return html_utils.block_join(obj_strings, sep="<b>&bull;</b>") or None

    @admin.display(ordering='extra_data', description=Item._meta.get_field('extra_data').verbose_name)
    def get_extra_data(self, item: Item) -> SafeString | dict:
        if not item.extra_data:
            # This should display "{}"
            return item.extra_data

        return pre_tag(item.extra_data, max_width="20em", max_num_lines=5)

    @admin.display(ordering='last_modified', description="last modified")
    def get_last_modified(self, item: Item) -> str:
        # noinspection PyUnresolvedReferences
        return long_datetime_format(item.last_modified)

    @admin.display(description="rendered material image")
    def get_material_img(self, item: Item) -> SafeString:
        if not item.material.image_url:
            return mark_safe("<i>No image URL found.</i>")
        return format_html(f"""
            <img src="{item.material.image_url}" alt="Image of {{}}."/>
        """, item.name)

    @override
    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .select_related(
                'tier', 'category', 'material',
                'minion', 'minion_item',
                *(f'minion_item__{field}' for field in MinionItem.RELATED_FIELDS),
            )
            .annotate(last_modified=Max('log__history_date'))
        )


class ItemConversionBaseAdmin(SimpleHistoryAdmin):
    list_display = ['__str__', 'get_input_items', 'get_output_item', 'get_num_output_items']
    list_filter = [
        'input_items_through__num_items',
        'num_output_items',
        'input_items__tier',
        'output_item__tier',
        ('input_items__category', admin.RelatedOnlyFieldListFilter),
        ('output_item__category', admin.RelatedOnlyFieldListFilter),
    ]
    search_fields = [
        'input_items__id', 'input_items__name',
        'output_item__id', 'output_item__name',
    ]

    raw_id_fields = ['output_item']

    @admin.display(description="input items")
    def get_input_items(self, item_conversion: ItemConversionBase) -> SafeString:
        item_num_strings = []
        input_item_through: ItemConversionThroughBase
        # noinspection PyProtectedMember
        for input_item_through in item_conversion._input_items_through.all():
            text = item_text(input_item_through.item, popup_link=False)
            item_html = link_to_admin_change_form(input_item_through.item, text=text)
            item_num_strings.append(
                num_items_text(input_item_through.num_items, input_item_through.item, item_html=item_html)
            )
        return html_utils.block_join(item_num_strings, sep="<b>&bull;</b>") or "∅"

    @admin.display(ordering='output_item__name', description="output item")
    def get_output_item(self, item_conversion: ItemConversionBase) -> SafeString:
        text = item_text(item_conversion.output_item, popup_link=False)
        return link_to_admin_change_form(item_conversion.output_item, text=text)

    @admin.display(ordering='num_output_items', description="number of output items")
    def get_num_output_items(self, item_conversion: ItemConversionBase) -> str:
        return standard_format_number(item_conversion.num_output_items)

    @override
    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .select_related('output_item__tier')
            .prefetch_related(
                'input_items__tier', 'input_items_through__item__tier',
            )
        )


class RecipeItemInline(admin.TabularInline):
    model = RecipeItem

    raw_id_fields = ['item']

    min_num = 1
    max_num = 9
    extra = 0


class RecipeAdmin(ItemConversionBaseAdmin):
    list_display = ItemConversionBaseAdmin.list_display + ['compacting']
    list_filter = ['compacting'] + ItemConversionBaseAdmin.list_filter
    list_editable = ['compacting']

    inlines = [RecipeItemInline]


class ForgeRecipeItemInline(admin.TabularInline):
    model = ForgeRecipeItem

    raw_id_fields = ['item']

    min_num = 1
    max_num = 9
    extra = 0


class ForgeRecipeAdmin(ItemConversionBaseAdmin):
    list_display = ['__str__', 'get_input_items', 'get_output_item', 'get_duration']
    list_filter = [
        'input_items_through__num_items',
        'input_items__tier',
        'output_item__tier',
        ('input_items__category', admin.RelatedOnlyFieldListFilter),
        ('output_item__category', admin.RelatedOnlyFieldListFilter),
    ]

    inlines = [ForgeRecipeItemInline]

    @admin.display(ordering='duration_seconds', description="duration")
    def get_duration(self, recipe: ForgeRecipe) -> str:
        return recipe.verbose_duration


class CompostableComponentAdmin(SimpleHistoryAdmin):
    list_display = ['get_id', 'get_item_ptr', 'organic_matter_quantity', 'get_amount_per_compost']
    search_fields = ['item_ptr__id', 'item_ptr__name']
    ordering = ['organic_matter_quantity']
    list_select_related = ['item_ptr__tier']

    raw_id_fields = ['item_ptr']

    @admin.display(ordering='item_ptr__pk', description=Item._meta.pk.verbose_name)
    def get_id(self, compostable: CompostableComponent) -> str:
        return compostable.item_ptr.pk

    @admin.display(ordering='item_ptr__name',
                   description=CompostableComponent._meta.get_field('item_ptr').verbose_name)
    def get_item_ptr(self, compostable: CompostableComponent) -> SafeString:
        text = item_text(compostable.item_ptr, popup_link=False)
        return link_to_admin_change_form(compostable.item_ptr, text=text)

    @admin.display(ordering='-organic_matter_quantity', description="amount per compost")
    def get_amount_per_compost(self, compostable: CompostableComponent) -> float:
        return CompostableComponent.ORGANIC_MATTER_PER_COMPOST / compostable.organic_matter_quantity


# noinspection DuplicatedCode
admin.site.register(ItemTier, ItemTierAdmin)
admin.site.register(ItemCategory, ItemCategoryAdmin)
admin.site.register(Material, MaterialAdmin)
admin.site.register(Item, ItemAdmin)
admin.site.register(Recipe, RecipeAdmin)
admin.site.register(ForgeRecipe, ForgeRecipeAdmin)
admin.site.register(CompostableComponent, CompostableComponentAdmin)
