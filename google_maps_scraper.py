import time
import json
import csv
import re
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


LIMIT = 50  # number of clinics to scrape


# -----------------------------------------
# LOAD COOKIES (GOOGLE LOGIN SESSION)
# -----------------------------------------
def load_cookie_set(driver, path, domain_url):
    driver.get(domain_url)
    time.sleep(3)

    with open(path, "r", encoding="utf-8") as f:
        cookies = json.load(f)

    for cookie in cookies:
        for key in ["sameSite", "storeId", "hostOnly"]:
            cookie.pop(key, None)

        if "domain" in cookie:
            cookie["domain"] = cookie["domain"].lstrip(".")

        try:
            driver.add_cookie(cookie)
        except:
            pass

    driver.get(domain_url)
    time.sleep(3)


# -----------------------------------------
# ROBUST REVIEW SCRAPER
# -----------------------------------------
def get_reviews(driver, short_wait=1.5):
    """
    Extracts review count in a robust way.
    Returns e.g. '382' or '' if not found.
    """

    selectors = [
        # Your exact provided absolute XPath
        '/html/body/div[1]/div[2]/div[9]/div[9]/div/div/div[1]/div[2]/div/div[1]/div/div/div[2]/div/div[1]/div[2]/div/div[1]/div[2]/span[2]/span/span',

        # Button with "reviews"
        "//button[contains(@aria-label, 'reviews')]//span[1]",
        "//button[contains(@aria-label, 'reviews')]",

        # Span with role=img and aria-label="382 reviews"
        "//span[@role='img' and contains(@aria-label, 'reviews')]",

        # Fallback: any element with 'reviews'
        "//*[contains(text(), 'reviews')]",
    ]

    def extract_number(text):
        if not text:
            return ""
        m = re.search(r'(\d[\d,]*)', text)
        if m:
            return m.group(1).replace(",", "")
        return ""

    # Try selectors
    for sel in selectors:
        try:
            elements = driver.find_elements(By.XPATH, sel)
            for el in elements:
                try:
                    aria = el.get_attribute("aria-label")
                    if aria:
                        n = extract_number(aria)
                        if n:
                            return n
                    text = el.text or el.get_attribute("innerText")
                    n = extract_number(text)
                    if n:
                        return n
                except:
                    continue
        except:
            continue

    time.sleep(short_wait)

    # Try again after short wait
    for sel in selectors:
        try:
            elements = driver.find_elements(By.XPATH, sel)
            for el in elements:
                try:
                    aria = el.get_attribute("aria-label")
                    if aria:
                        n = extract_number(aria)
                        if n:
                            return n
                    text = el.text or el.get_attribute("innerText")
                    n = extract_number(text)
                    if n:
                        return n
                except:
                    continue
        except:
            continue

    # Final fallback: page-source search
    try:
        src = driver.page_source

        # aria-label="382 reviews"
        m = re.search(r'aria-label=["\']?([\d,]+)\s+reviews', src, flags=re.I)
        if m:
            return m.group(1).replace(",", "")

        # (382)
        m = re.search(r'\((\d[\d,]*)\)', src)
        if m:
            return m.group(1).replace(",", "")

        # 382 reviews
        m = re.search(r'(\d[\d,]*)\s+reviews', src, flags=re.I)
        if m:
            return m.group(1).replace(",", "")
    except:
        pass

    return ""


# -----------------------------------------
# MAIN SCRAPER
# -----------------------------------------
def scrape_google_maps():

    options = Options()
    options.add_argument("--start-maximized")
    driver = webdriver.Chrome(options=options)

    load_cookie_set(driver, "google.json", "https://www.google.com/")
    load_cookie_set(driver, "maps.json", "https://www.google.com/maps")

    url = "https://www.google.com/maps/search/dentists+in+barcelona/"
    driver.get(url)
    time.sleep(4)

    wait = WebDriverWait(driver, 20)

    results_panel = wait.until(
        EC.presence_of_element_located((By.XPATH, '//div[@role="feed"]'))
    )

    for _ in range(40):
        driver.execute_script("arguments[0].scrollTop += 1200;", results_panel)
        time.sleep(2)

    time.sleep(3)  # give extra time for remaining clinics to load

    clinics = []

    cards = driver.find_elements(By.XPATH, '//div[@role="article"]')

    print("\nCollecting clinic names and links...\n")

    for card in cards:
        if len(clinics) >= LIMIT:
            break

        try:
            a = card.find_element(By.XPATH, './/a[contains(@class,"hfpxzc")]')
            raw_name = a.get_attribute("aria-label")
            name = raw_name.split(" · ")[0] if raw_name else ""
            url = a.get_attribute("href")

            if name and url:
                clinics.append({"name": name, "url": url})
                print(f"[{len(clinics)}/{LIMIT}] {name}")

        except:
            continue

    print("\nFinished Phase 1 — collected", len(clinics), "clinics.\n")

    print("Collecting details from each clinic...\n")

    results = []

    for i, clinic in enumerate(clinics, start=1):
        driver.get(clinic["url"])
        time.sleep(3)

        # PHONE
        try:
            phone_btn = driver.find_element(By.XPATH, '//button[contains(@aria-label, "Phone:")]')
            phone = phone_btn.get_attribute("aria-label").replace("Phone: ", "")
        except:
            phone = ""

        # WEBSITE
        try:
            website_btn = driver.find_element(By.XPATH, '//a[contains(@aria-label, "Website")]')
            website = website_btn.get_attribute("href")
        except:
            website = ""

        # REVIEWS (new single line)
        reviews = get_reviews(driver)

        results.append([
            clinic["name"],
            phone,
            website,
            reviews
        ])

        print(f"Scraped details for {i}/{LIMIT}: {clinic['name']}")

    driver.quit()

    with open("leads.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Name", "Phone", "Website", "Reviews"])
        writer.writerows(results)

    print("\n🎉 DONE — Saved leads.csv successfully.\n")


if __name__ == "__main__":
    scrape_google_maps()
