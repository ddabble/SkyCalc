import json

from django.contrib import admin
from django.db.models import Count
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from util import html_utils
from util.admin_utils import link_to_admin_change_form, list_filter_factory
from util.color_utils import MinecraftColor
from util.misc_utils import format_num_str, get_attrs
from util.templatetags.html_tags import colored_text
from .forms import ItemForm
from .models import Item, ItemCategory, ItemTier, Material, Recipe, RecipeItem
from .templatetags.item_tags import item_text, tier_colored_text


class ItemTierAdmin(admin.ModelAdmin):
    list_display = ['get_name', 'value', 'get_color_code', 'get_num_items']
    ordering = ['value']

    @admin.display(ordering='name', description="name")
    def get_name(self, item_tier: ItemTier):
        return tier_colored_text(item_tier.name, item_tier)

    @admin.display(ordering='color_code', description="color code")
    def get_color_code(self, item_tier: ItemTier):
        text = mark_safe(f"<b>{item_tier.color_code_display}</b>")
        return tier_colored_text(text, item_tier)

    @admin.display(ordering='item_count', description="number of items")
    def get_num_items(self, item_tier: ItemTier):
        # noinspection PyUnresolvedReferences
        return item_tier.item_count

    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .annotate(item_count=Count('items'))  # Facilitates querying `item_count`
        )


class ItemCategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'get_num_items']
    ordering = ['name']

    @admin.display(ordering='item_count', description="number of items")
    def get_num_items(self, item_category: ItemCategory):
        # noinspection PyUnresolvedReferences
        return item_category.item_count

    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .annotate(item_count=Count('items'))  # Facilitates querying `item_count`
        )


class MaterialAdmin(admin.ModelAdmin):
    list_display = ['base_material_id', 'glowing', 'get_color_code', 'get_skull_skin', 'get_num_items']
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
    ordering = ['base_material_id']

    @admin.display(ordering='color_code', description="color code")
    def get_color_code(self, material: Material):
        if not material.color_code:
            return None

        text = mark_safe(f"<b>{material.color_code_display}</b>")
        return colored_text(text, material.color_code_display)

    @admin.display(ordering='skull_skin', description="skull skin")
    def get_skull_skin(self, material: Material):
        if not material.skull_skin:
            return None

        return format_html("""<details>
            <summary>Skull skin (Base64)</summary>
            <pre style="max-width: 25em; white-space: pre-wrap; word-wrap: break-word;">
                {}
            </pre>
        </details>""", material.skull_skin)

    @admin.display(ordering='item_count', description="number of items")
    def get_num_items(self, item_category: ItemCategory):
        # noinspection PyUnresolvedReferences
        return item_category.item_count

    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .annotate(item_count=Count('items'))  # Facilitates querying `item_count`
        )


class ItemAdmin(admin.ModelAdmin):
    MINION_ITEM_RELATED_FIELDS = ('speed_booster', 'minion_fuel', 'automated_shipping', 'minion_upgrade')
    MINION_ITEM_RELATED_MANAGER_FIELDS = ('item_converters',)

    list_display = [
        'id', 'get_name', 'get_tier', 'get_category', 'get_material', 'get_related_objects',
        'npc_sell_price', 'get_extra_data',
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
            lambda qs, yes_filter: (
                qs.filter(material__in=Material.objects.has_skull_skin()) if yes_filter
                else qs.filter(material__in=Material.objects.has_non_skull_skin())
            ),
        ),
    ]
    search_fields = ['id', 'name', 'material__base_material_id', 'material__skull_skin', 'extra_data']
    ordering = ['id']

    form = ItemForm
    raw_id_fields = ['material']

    @admin.display(ordering='name', description="name")
    def get_name(self, item: Item):
        text = mark_safe(f"<b>{item.name}</b>")
        return tier_colored_text(text, item.tier)

    @admin.display(ordering='tier__value', description="tier")
    def get_tier(self, item: Item):
        return link_to_admin_change_form(item.tier, text=tier_colored_text(item.tier, item.tier))

    @admin.display(ordering='category__name', description="category")
    def get_category(self, item: Item):
        return link_to_admin_change_form(item.category) if item.category else None

    @admin.display(description="material")
    def get_material(self, item: Item):
        return link_to_admin_change_form(item.material) if item.material else None

    @admin.display(description="related objects")
    def get_related_objects(self, item: Item):
        related_objects = list(get_attrs(item, [
            'minion', 'minion_item',
            *(f'minion_item.{field}' for field in self.MINION_ITEM_RELATED_FIELDS),
        ], none_if_error=True))
        if hasattr(item, 'minion_item'):
            for field in self.MINION_ITEM_RELATED_MANAGER_FIELDS:
                related_objects.extend(getattr(item.minion_item, field).all())

        obj_strings = [
            link_to_admin_change_form(obj)
            for obj in related_objects if obj
        ]
        return html_utils.block_join(obj_strings, sep="<b>&bull;</b>") or None

    @admin.display(ordering='extra_data', description="extra data")
    def get_extra_data(self, item: Item):
        if not item.extra_data:
            # This should display "{}"
            return item.extra_data

        prettified_json = json.dumps(item.extra_data, indent=4, ensure_ascii=False)
        return format_html("""<details>
            <summary>Extra data</summary>
            <pre>{}</pre>
        </details>""", prettified_json)

    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .select_related(
                'tier', 'category', 'material',
                'minion', 'minion_item',
                *(f'minion_item__{field}' for field in self.MINION_ITEM_RELATED_FIELDS),
            ).prefetch_related(
                *(f'minion_item__{field}' for field in self.MINION_ITEM_RELATED_MANAGER_FIELDS),
            )
        )


class RecipeItemInline(admin.TabularInline):
    model = RecipeItem

    raw_id_fields = ['item']

    min_num = 1
    max_num = 9
    extra = 0


class RecipeAdmin(admin.ModelAdmin):
    list_display = ['__str__', 'get_input_items', 'get_output_item', 'num_output_items', 'compacting']
    list_filter = [
        'compacting',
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
    list_editable = ['compacting']

    inlines = [RecipeItemInline]
    raw_id_fields = ['output_item']

    @admin.display(description="input items")
    def get_input_items(self, recipe: Recipe):
        item_num_strings = [
            mark_safe(f"""
                {colored_text(format_num_str(recipe_item.num_items), MinecraftColor.GREEN.value)}
                {item_text(recipe_item.item, admin_link=True)}
            """)
            for recipe_item in recipe.input_items_through.all()
        ]
        return html_utils.block_join(item_num_strings, sep="<b>&bull;</b>")

    @admin.display(ordering='output_item__name', description="output item")
    def get_output_item(self, recipe: Recipe):
        return item_text(recipe.output_item, admin_link=True)

    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .select_related('output_item__tier')
            .prefetch_related(
                'input_items__tier', 'input_items_through__item__tier',
            )
        )


admin.site.register(ItemTier, ItemTierAdmin)
admin.site.register(ItemCategory, ItemCategoryAdmin)
admin.site.register(Material, MaterialAdmin)
admin.site.register(Item, ItemAdmin)
admin.site.register(Recipe, RecipeAdmin)
