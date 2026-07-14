from selenium import webdriver
from selenium.webdriver.common.by import By

# 1. Initialize the browser (Selenium automatically handles the driver downloads)
driver = webdriver.Chrome()

# 2. Open a website
driver.get("https://www.primevideo.com/")

# 3. Find an element (e.g., the page header)
header = driver.find_element(By.TAG_NAME, "h1")

# 4. Extract data
print(header.text) # Outputs: Quotes to Scrape

# 5. Always close the browser when finished
driver.quit()
