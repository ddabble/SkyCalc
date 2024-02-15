from typing import override

from bs4 import BeautifulSoup
from django import forms

from .models import APIResponseCache, HTMLAPIResponseCache, JSONAPIResponseCache


class APIResponseCacheForm(forms.ModelForm):
    class Meta:
        model: APIResponseCache
        fields = '__all__'
        widgets = {
            'response': forms.Textarea(attrs={
                'cols': 150,
                'rows': 50,
            }),
        }

    @override
    def clean(self):
        cleaned_data = super().clean()
        name: str | None = cleaned_data.get('name')
        response: dict | str | None = cleaned_data.get('response')

        if name and response:
            response = cleaned_data['response'] = APIResponseCacheResponseForm.get_cleaned_response(name, response)

        return cleaned_data


class JSONAPIResponseCacheForm(APIResponseCacheForm):
    class Meta(APIResponseCacheForm.Meta):
        model = JSONAPIResponseCache


class HTMLAPIResponseCacheForm(APIResponseCacheForm):
    class Meta(APIResponseCacheForm.Meta):
        model = HTMLAPIResponseCache


# --- Forms for the `response` field ---

class APIResponseCacheResponseForm(APIResponseCacheForm):
    class Meta(APIResponseCacheForm.Meta):
        fields = ['response']

    def clean_response(self) -> dict | str:
        response: dict | str = self.cleaned_data['response']
        return self.get_cleaned_response(self.instance.name, response)

    @staticmethod
    def get_cleaned_response(name: str, response: dict | str) -> dict | str:
        cleaned_response = response
        if name == JSONAPIResponseCache.HYPIXEL_BAZAAR_API.name:
            cleaned_response = JSONAPIResponseCacheResponseForm.get_cleaned_hypixel_bazaar_api_response(response)
        elif name == JSONAPIResponseCache.HYPIXEL_ITEMS_API.name:
            pass
        elif name == HTMLAPIResponseCache.WIKI_MINION_DATA.name:
            cleaned_response = HTMLAPIResponseCacheResponseForm.get_cleaned_wiki_minion_data_response(response)
        return cleaned_response


class JSONAPIResponseCacheResponseForm(APIResponseCacheResponseForm):
    class Meta(APIResponseCacheResponseForm.Meta):
        model = JSONAPIResponseCache

    @staticmethod
    def get_cleaned_hypixel_bazaar_api_response(response: dict) -> dict:
        for _item_id, product_dict in response['products'].items():
            product_dict.pop('buy_summary', None)
            product_dict.pop('sell_summary', None)

        return response


class HTMLAPIResponseCacheResponseForm(APIResponseCacheResponseForm):
    class Meta(APIResponseCacheResponseForm.Meta):
        model = HTMLAPIResponseCache

    @staticmethod
    def get_cleaned_wiki_minion_data_response(response: str) -> str:
        soup = BeautifulSoup(response, 'html.parser')
        body_tag = soup.find("body")
        if not body_tag:
            # Assuming the response contents have already been cleaned
            return response

        lua_script = body_tag.find("main").find(id="content").find("pre", class_="mw-code").get_text()

        lua_table_code = lua_script.strip().removeprefix('return').strip()
        return lua_table_code
