#!/usr/bin/env python3
"""
Scrape NCSL AI Legislation Database for California + Health Use.
Extracts: bill number, year, title for each matching law.
Uses BeautifulSoup to parse results; uses Selenium to load the dynamic table
(site loads data via JavaScript). Run with --selenium for full scraping.
"""

import argparse
import csv
import sys
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.support.ui import Select
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.common.action_chains import ActionChains
    HAS_SELENIUM = True
except ImportError:
    HAS_SELENIUM = False


URL = "https://www.ncsl.org/financial-services/artificial-intelligence-legislation-database"


def get_driver(headless: bool = True):
    """Create Chrome WebDriver with optional headless mode."""
    opts = Options()
    if headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--window-size=1920,1080")
    return webdriver.Chrome(options=opts)


def apply_filters(driver):
    """Select Health Use and California, then wait for results to load."""
    wait = WebDriverWait(driver, 15)
    # Wait for page to be interactive (table or filter area)
    wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "table, [class*='filter'], select, [id*='topic'], [id*='state']")))

    # Try standard <select> elements first
    for select in driver.find_elements(By.TAG_NAME, "select"):
        try:
            s = Select(select)
            for opt in s.options:
                if "Health Use" in (opt.text or ""):
                    s.select_by_visible_text("Health Use")
                    break
                if "California" in (opt.text or ""):
                    s.select_by_visible_text("California")
                    break
        except Exception:
            continue

    # Fallback: click any clickable element containing "Health Use" or "California"
    actions = ActionChains(driver)
    for el in driver.find_elements(By.XPATH, "//*[contains(text(), 'Health Use') or contains(text(), 'California')]"):
        try:
            if el.is_displayed() and el.is_enabled():
                actions.move_to_element(el).click().perform()
                time.sleep(0.5)
        except Exception:
            continue

    time.sleep(2)
    for btn in driver.find_elements(By.CSS_SELECTOR, "button, input[type='submit']"):
        try:
            if btn.is_displayed() and ("search" in (btn.get_attribute("value") or "").lower() or "apply" in (btn.text or "").lower() or "go" in (btn.text or "").lower()):
                btn.click()
                break
        except Exception:
            continue
    time.sleep(3)


def parse_results(html: str) -> list[dict]:
    """Parse the page HTML with BeautifulSoup; return list of {bill_number, year, title}."""
    soup = BeautifulSoup(html, "html.parser")
    rows = []

    # StateNet tables often use table with thead / tbody and links for bill numbers
    tables = soup.find_all("table")
    for table in tables:
        tbody = table.find("tbody") or table
        for tr in tbody.find_all("tr"):
            cells = tr.find_all(["td", "th"])
            if len(cells) < 2:
                continue
            row_text = [c.get_text(strip=True) for c in cells]
            # Bill number is often first column or in a link
            bill_link = tr.find("a", href=True)
            bill_number = ""
            if bill_link and ("bill" in (bill_link.get("href") or "").lower() or "legislation" in (bill_link.get("href") or "").lower()):
                bill_number = bill_link.get_text(strip=True)
            if not bill_number and row_text:
                bill_number = row_text[0]
            # Year often second column or in a 4-digit number
            year = ""
            for part in row_text:
                if part.isdigit() and len(part) == 4 and 2020 <= int(part) <= 2030:
                    year = part
                    break
            # Title is usually the longer text (description)
            title = ""
            for part in row_text:
                if part != bill_number and part != year and len(part) > 20:
                    title = part
                    break
            if not title and len(row_text) >= 3:
                title = row_text[-1] if len(row_text[-1]) > len(row_text[0]) else " ".join(row_text[2:])
            if bill_number or year or title:
                rows.append({
                    "bill_number": bill_number,
                    "year": year,
                    "title": title or "—",
                })

    # Deduplicate by bill_number + year
    seen = set()
    unique = []
    for r in rows:
        key = (r["bill_number"], r["year"])
        if key not in seen and (r["bill_number"] or r["title"]):
            seen.add(key)
            unique.append(r)
    return unique


def scrape_ncsl_health_california(headless: bool = True) -> list[dict]:
    """Load NCSL page, apply Health Use + California, parse table with BeautifulSoup."""
    driver = get_driver(headless=headless)
    try:
        driver.get(URL)
        WebDriverWait(driver, 15).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        time.sleep(2)  # Let dynamic content start loading
        apply_filters(driver)
        html = driver.page_source
        return parse_results(html)
    finally:
        driver.quit()


def scrape_with_requests() -> list[dict]:
    """Fetch page with requests and parse with BeautifulSoup. Table may be empty if site loads data via JS."""
    headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
    r = requests.get(URL, headers=headers, timeout=30)
    r.raise_for_status()
    return parse_results(r.text)


def main():
    parser = argparse.ArgumentParser(description="Scrape NCSL AI laws: Health Use, California")
    parser.add_argument("--selenium", action="store_true", help="Use Selenium (required for dynamic table)")
    parser.add_argument("--no-headless", action="store_true", help="Show browser window (with --selenium)")
    parser.add_argument("-o", "--output", default="ncsl_health_ca_laws.csv", help="Output CSV path")
    args = parser.parse_args()

    if args.selenium and not HAS_SELENIUM:
        print("Error: --selenium requires selenium. Install with: pip install selenium")
        sys.exit(1)

    print("NCSL AI Legislation Database — Health Use, California")
    if args.selenium:
        print("Loading with Selenium...")
        results = scrape_ncsl_health_california(headless=not args.no_headless)
    else:
        print("Fetching with requests (table may be empty if site uses JavaScript)...")
        results = scrape_with_requests()
        if not results:
            print("No table data in static HTML. Run with --selenium to load the dynamic table.")

    out_path = Path(args.output)
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["bill_number", "year", "title"])
        w.writeheader()
        w.writerows(results)
    print(f"Found {len(results)} laws. Saved to {out_path}")
    for r in results:
        title = (r["title"] or "")[:70]
        if len(r["title"] or "") > 70:
            title += "…"
        print(f"  {r['bill_number']} ({r['year']}) — {title}")


if __name__ == "__main__":
    main()
