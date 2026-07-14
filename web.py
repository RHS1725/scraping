"""
Refined Glassdoor job scraper.

Key changes from the original:
- Uses modern Selenium (4.x) API: By.* locators instead of deprecated
  find_element_by_* / find_elements_by_* methods.
- Uses webdriver-manager so you don't need to hardcode a chromedriver path.
- Uses WebDriverWait / expected_conditions instead of hardcoded time.sleep()
  calls, which is faster and more reliable.
- Wraps risky operations in helper functions to avoid deeply nested try/except.
- Left-hand job list selectors now use stable data-test attributes
  (e.g. li[data-test="jobListing"], a[data-test="job-title"]) instead of
  Glassdoor's hashed CSS classes, based on an inspected DOM snapshot.
- NOTE: the right-hand detail pane selectors (company name, description,
  rating, pagination button) were NOT visible in that snapshot and are
  best-guess placeholders. Inspect that part of the page yourself and
  update scrape_detail_pane() / the pagination selector before relying
  on them.
"""

import time
import pandas as pd

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    NoSuchElementException,
    ElementClickInterceptedException,
    TimeoutException,
)
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager


DEFAULT_WAIT = 10  # seconds, used for explicit waits


def build_driver(headless: bool = False) -> webdriver.Chrome:
    """Create and configure a Chrome webdriver instance."""
    options = webdriver.ChromeOptions()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument("--window-size=1120,1000")
    options.add_argument("--disable-blink-features=AutomationControlled")

    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    return driver


def safe_text(driver, by, selector, default=-1):
    """Return element text, or `default` if the element isn't found."""
    try:
        return driver.find_element(by, selector).text
    except NoSuchElementException:
        return default


def safe_click(driver, by, selector):
    """Click an element if present; ignore if it doesn't exist or can't be clicked."""
    try:
        driver.find_element(by, selector).click()
        return True
    except (NoSuchElementException, ElementClickInterceptedException):
        return False


def dismiss_popups(driver):
    """Close any sign-up modal / overlay that may appear."""
    safe_click(driver, By.CLASS_NAME, "selected")
    safe_click(driver, By.CSS_SELECTOR, '[class*="ModalStyle__xBtn"]')
    # Newer Glassdoor close-button pattern (seen as of mid-2026):
    safe_click(driver, By.CSS_SELECTOR, 'button[aria-label="Close"]')


def wait_for(driver, by, selector, timeout=DEFAULT_WAIT):
    """Wait until an element is present, return it (or None on timeout)."""
    try:
        return WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((by, selector))
        )
    except TimeoutException:
        return None


def scrape_card_summary(card):
    """
    Pull the fields that are already visible directly on the job-card list
    item, WITHOUT needing to click into it. These use data-test attributes,
    which are far more stable than Glassdoor's hashed CSS class names
    (e.g. JobCard_jobCardWrapper__vX29z changes on every deploy).
    """
    job_id = card.get_attribute("data-jobid") or -1

    title_el = None
    try:
        title_el = card.find_element(By.CSS_SELECTOR, 'a[data-test="job-title"]')
    except NoSuchElementException:
        pass

    job_title = title_el.text if title_el else -1
    job_url = title_el.get_attribute("href") if title_el else -1

    def card_text(selector, default=-1):
        try:
            return card.find_element(By.CSS_SELECTOR, selector).text
        except NoSuchElementException:
            return default

    return {
        "Job ID": job_id,
        "Job Title": job_title,
        "Job URL": job_url,
        "Location": card_text('div[data-test="emp-location"]'),
        "Salary Estimate": card_text('div[data-test="detailSalary"]'),
        "Listing Age": card_text('div[data-test="job-age"]'),
    }


def scrape_detail_pane(driver, verbose=False):
    """
    Scrape fields from the right-hand detail pane after clicking a job card.
    NOTE: the exact selectors here (company name, description, rating,
    company-overview fields) are NOT verified against current Glassdoor
    markup -- only the left-hand job list was visible in the DOM snapshot
    used to build this script. Inspect the detail pane yourself (right
    column of the TwoColumnLayout) and adjust these selectors before relying
    on this function.
    """
    company_name = safe_text(driver, By.CSS_SELECTOR, '[data-test="employerName"]')
    job_description = safe_text(driver, By.CSS_SELECTOR, '[class*="JobDetails_jobDescription"]')
    rating = safe_text(driver, By.CSS_SELECTOR, '[data-test="rating"]')

    details = {
        "Company Name": company_name,
        "Job Description": job_description,
        "Rating": rating,
    }

    if verbose:
        for k, v in details.items():
            preview = v[:200] if isinstance(v, str) else v
            print(f"{k}: {preview}")
        print("-" * 60)

    return details


def get_jobs(keyword: str, num_jobs: int, verbose: bool = False, headless: bool = False) -> pd.DataFrame:
    """Gather job postings from Glassdoor as a DataFrame."""
    driver = build_driver(headless=headless)
    jobs = []

    search_url = (
        "https://www.glassdoor.com/Job/jobs.htm?"
        f'sc.keyword="{keyword}"'
        "&locT=C&locId=1147401&locKeyword=San%20Francisco,%20CA"
        "&jobType=all&fromAge=-1&minSalary=0&includeNoSalaryJobs=true"
        "&radius=100&cityId=-1&minRating=0.0&industryId=-1&sgocId=-1"
        "&seniorityType=all&companyId=-1&employerSizes=0"
        "&applicationType=0&remoteWorkType=0"
    )

    try:
        driver.get(search_url)

        while len(jobs) < num_jobs:
            wait_for(driver, By.CSS_SELECTOR, 'li[data-test="jobListing"]', timeout=DEFAULT_WAIT)
            dismiss_popups(driver)

            job_cards = driver.find_elements(By.CSS_SELECTOR, 'li[data-test="jobListing"]')
            if not job_cards:
                print("No job listings found on this page — selectors may be outdated.")
                break

            for card in job_cards:
                if len(jobs) >= num_jobs:
                    break

                print(f"Progress: {len(jobs)}/{num_jobs}")

                # Fields available directly on the card, no click needed
                summary = scrape_card_summary(card)

                # Click into the card to load the detail pane on the right
                try:
                    card.find_element(By.CSS_SELECTOR, 'a[data-test="job-title"]').click()
                except (NoSuchElementException, ElementClickInterceptedException):
                    dismiss_popups(driver)
                    try:
                        card.find_element(By.CSS_SELECTOR, 'a[data-test="job-title"]').click()
                    except Exception:
                        pass

                time.sleep(1)  # brief pause for detail pane to start rendering
                detail = scrape_detail_pane(driver, verbose=verbose)

                jobs.append({**summary, **detail})

            if len(jobs) >= num_jobs:
                break

            clicked_next = safe_click(driver, By.CSS_SELECTOR, 'button[data-test="pagination-next"]')
            if not clicked_next:
                print(
                    f"Scraping terminated before reaching target number of jobs. "
                    f"Needed {num_jobs}, got {len(jobs)}."
                )
                break

    finally:
        driver.quit()

    return pd.DataFrame(jobs)


if __name__ == "__main__":
    df = get_jobs(keyword="data scientist", num_jobs=10, verbose=True, headless=False)
    df.to_csv("glassdoor_jobs.csv", index=False)
    print(df.head())