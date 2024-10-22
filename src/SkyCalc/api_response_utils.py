from typing import TYPE_CHECKING

from django.db.models import TextChoices

from item.models import Item

if TYPE_CHECKING:
    # This import can only be used for type checking
    from calc.views.minion import BoughtFromEnum


class BazaarPriceChoice(TextChoices):
    BUY = 'buyPrice', "Buy (create sell offers)"
    SELL = 'sellPrice', "Sell (sell instantly)"

    def get_price(self, item: Item, bazaar_api_response: dict) -> float | None:
        bazaar_item_data: dict = bazaar_api_response['products']
        product_dict: dict | None = bazaar_item_data.get(item.pk)
        if not product_dict:
            return None
        return float(product_dict['quick_status'][self.value])

    def get_price__and__bought_from(self, item: Item, bazaar_api_response: dict
                                    ) -> tuple[float | None, 'BoughtFromEnum']:
        from calc.views.minion import BoughtFromEnum  # Avoids circular importing

        price = self.get_price(item, bazaar_api_response)
        if price is not None:
            bought_from = BoughtFromEnum.BAZAAR
        else:
            bought_from = BoughtFromEnum.NONE__NOT_ON_BAZAAR
            price = 0
        return price, bought_from
