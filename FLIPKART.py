import requests
from bs4 import BeautifulSoup
import pandas as pd

url = "https://www.flipkart.com/search?q=mobiles"

headers = {
    "User-Agent": "Mozilla/5.0"
}

response = requests.get(url, headers=headers)

soup = BeautifulSoup(response.text, "html.parser")

names = []
prices = []
ratings = []

products = soup.find_all("div", class_="_1AtVbE")

for product in products:
    name = product.find("div", class_="_4rR01T")
    price = product.find("div", class_="_30jeq3")
    rating = product.find("div", class_="_3LWZlK")

    if name and price and rating:
        names.append(name.text)
        prices.append(price.text)
        ratings.append(rating.text)

df = pd.DataFrame({
    "Name": names,
    "Price": prices,
    "Rating": ratings
})

df.to_csv("flipkart_mobiles.csv", index=False)

print(df.head())