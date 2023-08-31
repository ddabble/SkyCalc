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

    def get_price__and__bought_from(self, item: Item, bazaar_api_response: dict) -> tuple[float | None, str]:
        price = self.get_price(item, bazaar_api_response)
        if price is not None:
            bought_from = "bought from the Bazaar"
        else:
            bought_from = "not on the Bazaar"
            price = 0
        return price, bought_from
