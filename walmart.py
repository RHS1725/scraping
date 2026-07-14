import time
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

def scrape_walmart_product(url):
    # 1. Setup undetected chrome options
    options = uc.ChromeOptions()
    options.add_argument('--headless') # Run without opening a physical window
    options.add_argument('--disable-gpu')
    options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

    # 2. Initialize the driver
    driver = uc.Chrome(options=options)
    
    try:
        # 3. Load the page
        driver.get(url)
        
        # Human-like delay to let dynamic JS load completely
        time.sleep(5) 
        
        # 4. Wait for the pricing element to render via CSS Selectors
        # Note: Walmart frequently changes class names, check current HTML structure
        price_element = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, '[data-testid="price-wrap"]'))
        )
        title_element = driver.find_element(By.CSS_SELECTOR, 'h1')
        
        # 5. Extract data
        product_title = title_element.text
        product_price = price_element.text
        
        print(f"Title: {product_title}")
        print(f"Price: {product_price}")
        
    except Exception as e:
        print(f"An error occurred: {e}")
        # Capture a screenshot to see if a CAPTCHA or block page appeared
        driver.save_screenshot('walmart_block_check.png')
        
    finally:
        driver.quit()

# Example Target URL
target_url = "https://walmart.com"
scrape_walmart_product(target_url)
