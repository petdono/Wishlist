import requests
from bs4 import BeautifulSoup

def get_headers():
    return {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.36"
    }

def get_soup(url):
    response = requests.get(url, headers=get_headers())
    response.raise_for_status()
    return BeautifulSoup(response.content, 'html.parser')

def scrape_amazon(soup):
    title = soup.find(id="productTitle").get_text().strip()
    price_whole = soup.find('span', {'class': 'a-price-whole'})
    price_fraction = soup.find('span', {'class': 'a-price-fraction'})
    price = f"{price_whole.get_text().strip()}{price_fraction.get_text().strip()}" if price_whole and price_fraction else "N/A"
    description = soup.find(id="feature-bullets").get_text().strip()
    image = soup.find(id="landingImage")['src']
    return {"name": title, "price": price, "description": description, "image": image}

def scrape_pcpartpicker(soup):
    title = soup.find('h1', class_='page-title').get_text().strip()
    price = soup.find('td', class_='td__price').get_text().strip().replace('$', '')
    description_elements = soup.select('.specs--detailed .group')
    description = "\n".join([f"{group.find('h3').get_text().strip()}: {group.find('div').get_text().strip()}" for group in description_elements])
    image = soup.select_one('.part-image img')['src']
    return {"name": title, "price": price, "description": description, "image": image}

def scrape_product_data(url):
    soup = get_soup(url)
    if "amazon.com" in url:
        return scrape_amazon(soup)
    elif "pcpartpicker.com" in url:
        return scrape_pcpartpicker(soup)
    else:
        return None
