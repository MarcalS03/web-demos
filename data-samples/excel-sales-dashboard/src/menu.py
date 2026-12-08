"""The Saltmarsh Café & Kitchen product list used by the generator and the cleaner.

Prices match the menu on the restaurant demo site (restaurant/index.html).
The drinks list and the Supper Club set menu are not printed on the site, so their
prices are invented here, at levels typical of an Irish café in 2025.

Each product has the canonical name used in the cleaned data, a category, a price
and the old till's short button label. The till was replaced on 1 July 2025: the
old till (January to June) printed the short labels, the new one prints full names.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Product:
    name: str
    category: str
    price: float
    old_till_label: str


PRODUCTS = [
    # Breakfast (8:00-11:30, weekends until 12:30)
    Product("The Saltmarsh Full Irish", "Breakfast", 15.50, "FULL IRISH"),
    Product("Smoked Haddock Benedict", "Breakfast", 14.00, "HADDOCK BENNY"),
    Product("Avocado & Poached Eggs", "Breakfast", 12.50, "AVO EGGS"),
    Product("Buttermilk Pancakes", "Breakfast", 11.00, "PANCAKES"),
    Product("Cooley Oat Porridge", "Breakfast", 7.50, "PORRIDGE"),
    Product("Bay Breakfast Bap", "Breakfast", 8.50, "BREKKIE BAP"),
    # Lunch (12:00-16:30, Sunday until 16:00)
    Product("Saltmarsh Seafood Chowder", "Lunch", 12.50, "CHOWDER"),
    Product("Carlingford Oysters", "Lunch", 16.00, "OYSTERS 6"),
    Product("Beer-Battered Hake & Chips", "Lunch", 18.50, "HAKE & CHIPS"),
    Product("Clogherhead Crab Toastie", "Lunch", 14.50, "CRAB TOASTIE"),
    Product("Beetroot & Goat's Cheese Salad", "Lunch", 12.00, "BEET SALAD"),
    Product("Soup of the Day", "Lunch", 7.00, "SOUP"),
    # Supper (Thursday to Saturday, 18:00-21:30)
    Product("Smoked Mackerel Pâté", "Supper", 10.00, "MACKEREL PATE"),
    Product("Steamed Mussels", "Supper", 13.50, "MUSSELS"),
    Product("Cooley Lamb Rump", "Supper", 29.00, "LAMB RUMP"),
    Product("Pan-Roast Hake", "Supper", 26.00, "PAN HAKE"),
    Product("Wild Mushroom & Barley Risotto", "Supper", 19.50, "RISOTTO"),
    Product("Sticky Toffee Pudding", "Supper", 8.50, "STP"),
    Product("Supper Club Set Menu", "Supper", 42.00, "SUPPER CLUB"),
    # Coffee & bakes (all day)
    Product("Flat White", "Coffee & bakes", 3.70, "FLAT WHITE"),
    Product("Americano", "Coffee & bakes", 3.30, "AMERICANO"),
    Product("Latte", "Coffee & bakes", 3.90, "LATTE"),
    Product("Cappuccino", "Coffee & bakes", 3.80, "CAPPUCCINO"),
    Product("Pot of Tea", "Coffee & bakes", 3.00, "TEA POT"),
    Product("Hot Chocolate", "Coffee & bakes", 3.90, "HOT CHOC"),
    Product("Fruit Scone, Jam & Cream", "Coffee & bakes", 4.20, "SCONE"),
    Product("Lemon Drizzle Slice", "Coffee & bakes", 4.50, "LEMON DRIZZLE"),
    Product("Sourdough Loaf to Take Home", "Coffee & bakes", 6.50, "SOURDOUGH LOAF"),
    # Cold drinks, wine and beer
    Product("Fresh Orange Juice", "Drinks", 4.00, "OJ"),
    Product("Sparkling Water", "Drinks", 2.80, "SPARKLING"),
    Product("Glass of House Wine", "Drinks", 8.50, "WINE GLASS"),
    Product("Bottle of House Wine", "Drinks", 32.00, "WINE BOTTLE"),
    Product("Craft Beer", "Drinks", 6.80, "CRAFT BEER"),
]

BY_NAME = {p.name: p for p in PRODUCTS}

CATEGORIES = ["Breakfast", "Lunch", "Supper", "Coffee & bakes", "Drinks"]
