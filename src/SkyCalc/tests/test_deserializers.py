from SkyCalc.deserializers.caching import *


c = RecipeItemCache()
c.get()
# []
c.get(item=Item.objects.get(name__iexact="iron ingot"))
# [<RecipeItem: 160x Iron Ingot for the recipe 160x Iron Ingot → 1x Enchanted Iron>, <RecipeItem: 9x Iron Ingot for the recipe 9x Iron Ingot → 1x Block of Iron>]
c.get(item=Item.objects.get(name__iexact="iron ingot"), recipe=Recipe.objects.get(pk=15))
# []
c.get(item=Item.objects.get(name__iexact="iron ingot"), recipe=Recipe.objects.get(pk=17))
# [<RecipeItem: 9x Iron Ingot for the recipe 9x Iron Ingot → 1x Block of Iron>]
c.get(item=Item.objects.get(name__iexact="iron ingot"), recipe=Recipe.objects.get(pk=16))
# [<RecipeItem: 160x Iron Ingot for the recipe 160x Iron Ingot → 1x Enchanted Iron>]
c.get(recipe=Recipe.objects.get(pk=16))
# [<RecipeItem: 160x Iron Ingot for the recipe 160x Iron Ingot → 1x Enchanted Iron>]
c.get(recipe=Recipe.objects.get(pk=142))
# [<RecipeItem: 1x Carrot for the recipe 1x Carrot + 9x Gold Nugget → 1x Golden Carrot>, <RecipeItem: 9x Gold Nugget for the recipe 1x Carrot + 9x Gold Nugget → 1x Golden Carrot>]
c.get(item=Item.objects.get(name__iexact="carrot"), recipe=Recipe.objects.get(pk=142))
# [<RecipeItem: 1x Carrot for the recipe 1x Carrot + 9x Gold Nugget → 1x Golden Carrot>]
c.get(item=Item.objects.get(name__iexact="carrot"), recipe=Recipe.objects.get(pk=73))
# [<RecipeItem: 160x Carrot for the recipe 160x Carrot → 1x Enchanted Carrot>]
c.get(item=Item.objects.get(name__iexact="carrot"), recipe=Recipe.objects.get(pk=72))
# []
c.get(item=Item.objects.get(name__iexact="carrot"))
# [<RecipeItem: 160x Carrot for the recipe 160x Carrot → 1x Enchanted Carrot>, <RecipeItem: 1x Carrot for the recipe 1x Carrot + 9x Gold Nugget → 1x Golden Carrot>]
Recipe.objects.filter(input_items=Item.objects.get(name__iexact="iron ingot")).order_by('input_items_through__num_items')
# <ItemConversionBaseQuerySet [<Recipe: 9x Iron Ingot → 1x Block of Iron>, <Recipe: 160x Iron Ingot → 1x Enchanted Iron>]>
Recipe.objects.filter(compacting="nor", input_items=Item.objects.get(name__iexact="iron ingot")).order_by('input_items_through__num_items')
# <ItemConversionBaseQuerySet [<Recipe: 9x Iron Ingot → 1x Block of Iron>]>
Recipe.objects.filter(compacting="no", input_items=Item.objects.get(name__iexact="iron ingot")).order_by('input_items_through__num_items')
# <ItemConversionBaseQuerySet []>
Recipe.objects.filter(compacting="sup", input_items=Item.objects.get(name__iexact="iron ingot")).order_by('input_items_through__num_items')
# <ItemConversionBaseQuerySet [<Recipe: 160x Iron Ingot → 1x Enchanted Iron>]>
