from collections.abc import Iterable
from typing import Final

from django.test import TestCase

from SkyCalc.deserializers.caching import RecipeItemCache
from item.models import Item
from util.misc_utils import powerset
from ..views.minion import CompactingChoice, MinionTableView


class MinionTableCalculationTests(TestCase):
    ALL_COMPACTING_CHOICES: Final[tuple[CompactingChoice, ...]] = tuple(CompactingChoice)
    COMPACTING_CHOICES_POWERSET: Final = tuple(powerset(ALL_COMPACTING_CHOICES))

    def test__get_compacted_items__returns_correct_items(self):
        cache = RecipeItemCache()
        iron = Item.objects.get(pk='IRON_INGOT')
        iron_block = Item.objects.get(pk='IRON_BLOCK')
        enchanted_iron = Item.objects.get(pk='ENCHANTED_IRON')

        def assert_compacted_items(input__item_to_num: dict[Item, int | float],
                                   compacting_options_: Iterable[CompactingChoice],
                                   expected_output__item_to_num: dict[Item, int | float]):
            output__item_to_num = MinionTableView.get_compacted_items(input__item_to_num, compacting_options_, cache,
                                                                      item_conversion_structs__out=[])
            self.assertDictEqual(output__item_to_num, expected_output__item_to_num)

        # No compacting
        for compacting_options in ([], [CompactingChoice.NO]):
            with self.subTest(compacting_options=compacting_options):
                assert_compacted_items(
                    {iron: 1000}, compacting_options,
                    {iron: 1000},
                )
                assert_compacted_items(
                    {iron: 1000, iron_block: 1000, enchanted_iron: 1000}, compacting_options,
                    {iron: 1000, iron_block: 1000, enchanted_iron: 1000},
                )
        # Normal compacting
        assert_compacted_items(
            {iron: 900}, [CompactingChoice.NORMAL],
            {iron_block: 100},
        )
        assert_compacted_items(
            {iron: 901.5}, [CompactingChoice.NORMAL],
            {iron_block: 100, iron: 1.5},
        )
        assert_compacted_items(
            {iron_block: 3, iron: 10}, [CompactingChoice.NORMAL],
            {iron_block: 4, iron: 1},
        )
        # Super compacting
        assert_compacted_items(
            {iron: 1600}, [CompactingChoice.SUPER],
            {enchanted_iron: 10},
        )
        assert_compacted_items(
            {iron: 1601.5}, [CompactingChoice.SUPER],
            {enchanted_iron: 10, iron: 1.5},
        )
        assert_compacted_items(
            {enchanted_iron: 3, iron: 161}, [CompactingChoice.SUPER],
            {enchanted_iron: 4, iron: 1},
        )
        # Normal and super compacting
        assert_compacted_items(
            {iron: 160 * 9}, [CompactingChoice.NORMAL, CompactingChoice.SUPER],
            {enchanted_iron: 9},
        )
        assert_compacted_items(
            {iron: 160 * 9 + 9.5}, [CompactingChoice.NORMAL, CompactingChoice.SUPER],
            {enchanted_iron: 9, iron_block: 1, iron: 0.5},
        )
        # All compacting choices (should be the same as for normal+super)
        assert_compacted_items(
            {iron: 160 * 9 + 9.5}, self.ALL_COMPACTING_CHOICES,
            {enchanted_iron: 9, iron_block: 1, iron: 0.5},
        )
        for item in (iron, iron_block, enchanted_iron):
            for compacting_options in self.COMPACTING_CHOICES_POWERSET:
                with self.subTest(item=item, compacting_options=compacting_options):
                    assert_compacted_items(
                        {item: 1}, compacting_options,
                        {item: 1},
                    )
        # Compacting should be done in "increasing" order (i.e. normal first, then super),
        # regardless of the order of the compacting options
        assert_compacted_items(
            {iron: 160}, [CompactingChoice.NORMAL, CompactingChoice.SUPER],
            {iron_block: 160 // 9, iron: 160 % 9},
        )
        assert_compacted_items(
            {iron: 160}, [CompactingChoice.SUPER, CompactingChoice.NORMAL],
            {iron_block: 160 // 9, iron: 160 % 9},
        )
        assert_compacted_items(
            {iron: 160}, [CompactingChoice.SUPER],
            {enchanted_iron: 1},
        )
        # Items with num 0 should be removed
        assert_compacted_items(
            {enchanted_iron: 0, iron_block: 0, iron: 0}, [CompactingChoice.NORMAL, CompactingChoice.SUPER],
            {},
        )

    def test__get_compacted_items__does_not_query_database_unnecessarily(self):
        iron = Item.objects.get(pk='IRON_INGOT')
        iron_block = Item.objects.get(pk='IRON_BLOCK')
        enchanted_iron = Item.objects.get(pk='ENCHANTED_IRON')

        with self.assertNumQueries(2):
            cache = RecipeItemCache()

        for items in powerset([iron, iron_block, enchanted_iron]):
            item_to_num = {
                item: 1000
                for item in items
            }
            for compacting_options in self.COMPACTING_CHOICES_POWERSET:
                with self.subTest(items=items, compacting_options=compacting_options), self.assertNumQueries(0):
                    MinionTableView.get_compacted_items(item_to_num, compacting_options, cache,
                                                        item_conversion_structs__out=[])
