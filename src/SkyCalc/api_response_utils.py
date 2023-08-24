from django.db.models import TextChoices

from item.models import Item


class BazaarPriceChoice(TextChoices):
    BUY = 'buyPrice', "Buy (create sell offers)"
    SELL = 'sellPrice', "Sell (sell instantly)"

    def get_price(self, item: Item, bazaar_api_response: dict) -> float | None:
        bazaar_item_data: dict = bazaar_api_response['products']
        product_dict: dict | None = bazaar_item_data.get(item.id)
        if not product_dict:
            return None
        return float(product_dict['quick_status'][self.value])
