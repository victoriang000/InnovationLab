#!/usr/bin/env python3
"""
Scrape NCSL AI Legislation Database with selected states and Topic = Health Use.
Uses BeautifulSoup to parse results; uses Selenium to load the page and submit filters.
Extracts: case number (bill number), title, year.
"""

import re
import sys
import time
from pathlib import Path
from typing import Optional

from bs4 import BeautifulSoup

try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait, Select
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.common.action_chains import ActionChains
    HAS_SELENIUM = True
except ImportError:
    HAS_SELENIUM = False
    Select = None


URL = "https://www.ncsl.org/financial-services/artificial-intelligence-legislation-database"

# Path to saved results HTML (updated every scrape; we parse from this file for accurate display)
RESULTS_HTML_FILE = Path(__file__).resolve().parent / "ncsl_results.html"

# 50 US states (excluding DC and territories) for checkbox options
US_50_STATES = [
    "Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado", "Connecticut",
    "Delaware", "Florida", "Georgia", "Hawaii", "Idaho", "Illinois", "Indiana", "Iowa",
    "Kansas", "Kentucky", "Louisiana", "Maine", "Maryland", "Massachusetts", "Michigan",
    "Minnesota", "Mississippi", "Missouri", "Montana", "Nebraska", "Nevada", "New Hampshire",
    "New Jersey", "New Mexico", "New York", "North Carolina", "North Dakota", "Ohio",
    "Oklahoma", "Oregon", "Pennsylvania", "Rhode Island", "South Carolina", "South Dakota",
    "Tennessee", "Texas", "Utah", "Vermont", "Virginia", "Washington", "West Virginia",
    "Wisconsin", "Wyoming",
]


def get_driver(headless: bool = True):
    """Create Chrome WebDriver."""
    opts = Options()
    if headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--window-size=1920,1080")
    opts.add_argument(
        "user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
    return webdriver.Chrome(options=opts)


def _click_element_with_text(driver, text: str, tag: str = "*") -> bool:
    """Click first visible element whose text contains `text`."""
    try:
        for el in driver.find_elements(By.XPATH, f"//{tag}[contains(normalize-space(), {repr(text)})]"):
            if el.is_displayed() and el.is_enabled():
                ActionChains(driver).move_to_element(el).click().perform()
                return True
    except Exception:
        pass
    return False


def _click_checkbox_or_label(driver, label_text: str) -> bool:
    """Click checkbox or its label by visible text (e.g. state name or 'Health Use'). Scrolls into view first."""
    # Try label that contains the text (common pattern for checkboxes)
    try:
        for el in driver.find_elements(By.XPATH, "//label[contains(., '%s')]" % label_text):
            if el.is_displayed():
                driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
                time.sleep(0.2)
                ActionChains(driver).move_to_element(el).click().perform()
                time.sleep(0.2)
                return True
    except Exception:
        pass
    # Try clickable span/div/a/li containing text (exact or contains)
    for tag in ["span", "div", "a", "li", "label"]:
        try:
            for el in driver.find_elements(By.XPATH, "//%s[contains(., '%s')]" % (tag, label_text)):
                if el.is_displayed() and el.is_enabled():
                    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
                    time.sleep(0.2)
                    ActionChains(driver).move_to_element(el).click().perform()
                    time.sleep(0.2)
                    return True
        except Exception:
            continue
    return False


def _click_clear_topics(driver) -> bool:
    """Click Clear for Topics (NCSL id=btnClearAllTopics)."""
    try:
        el = driver.find_element(By.ID, "btnClearAllTopics")
        if el.is_displayed() and el.is_enabled():
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
            time.sleep(0.15)
            el.click()
            time.sleep(0.4)
            return True
    except Exception:
        pass
    return False


def _click_clear_states(driver) -> bool:
    """Click Clear for States (NCSL id=btnClearAllStates)."""
    try:
        el = driver.find_element(By.ID, "btnClearAllStates")
        if el.is_displayed() and el.is_enabled():
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
            time.sleep(0.15)
            el.click()
            time.sleep(0.4)
            return True
    except Exception:
        pass
    return False


def apply_filters(driver, state_names: Optional[list[str]] = None):
    """Select Topic 'Health Use' and given states, then run search. Clears first so only selected apply."""
    if state_names is None:
        state_names = US_50_STATES
    wait = WebDriverWait(driver, 25)
    wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
    time.sleep(2)
    wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "table, [class*='filter'], select, label, [id*='topic'], [id*='state'], a")))
    time.sleep(1.5)

    _click_clear_topics(driver)
    time.sleep(0.5)
    _click_checkbox_or_label(driver, "Health Use")
    time.sleep(0.5)
    _click_clear_states(driver)
    time.sleep(0.5)
    for state in state_names:
        _click_checkbox_or_label(driver, state)
    time.sleep(0.5)

    # Year: select 2025 (exclude 2026 per user request)
    try:
        year_select = driver.find_element(By.CSS_SELECTOR, "select[id*='StateNetDB_ddlYear'], select#dnn_ctr34167_StateNetDB_ddlYear")
        Select(year_select).select_by_value("2025")
        time.sleep(0.3)
    except Exception:
        pass

    try:
        search_btn = driver.find_element(By.CSS_SELECTOR, "input[type='submit'][value='Search'], input[id*='StateNetDB_btnSearch'], #dnn_ctr34167_StateNetDB_btnSearch")
        if search_btn.is_displayed():
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", search_btn)
            time.sleep(0.2)
            search_btn.click()
    except Exception:
        for btn in driver.find_elements(By.CSS_SELECTOR, "button, input[type='submit'], input[type='button']"):
            try:
                t = (btn.text or btn.get_attribute("value") or "").lower()
                if btn.is_displayed() and ("search" in t or "apply" in t):
                    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
                    time.sleep(0.2)
                    ActionChains(driver).move_to_element(btn).click().perform()
                    break
            except Exception:
                continue

    # Wait until results header appears
    try:
        WebDriverWait(driver, 40).until(lambda d: "Total Bills:" in (d.page_source or ""))
    except Exception:
        pass
    time.sleep(2)

    # Parse expected count from "Total Bills: N" so we wait for the full list
    total_bills = 0
    try:
        match = re.search(r"Total Bills:\s*(\d+)", driver.page_source or "")
        if match:
            total_bills = int(match.group(1))
    except Exception:
        pass

    # Poll until we have at least total_bills links (or count stable for 3 polls)
    bill_selector = "a[href*='ID:bill:']"
    max_wait_sec = 90
    poll_interval = 2
    stable_polls = 3
    last_count = 0
    unchanged = 0
    t0 = time.time()
    while (time.time() - t0) < max_wait_sec:
        try:
            count = len(driver.find_elements(By.CSS_SELECTOR, bill_selector))
            if total_bills and count >= total_bills:
                break
            if count == last_count:
                unchanged += 1
                if unchanged >= stable_polls:
                    break
            else:
                unchanged = 0
            last_count = count
            # Scroll to bottom to trigger any lazy-loaded bills
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(0.5)
            driver.execute_script("window.scrollTo(0, 0);")
        except Exception:
            pass
        time.sleep(poll_interval)

    # Final scroll and wait so DOM is complete
    try:
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(3)
        driver.execute_script("window.scrollTo(0, 0);")
        time.sleep(2)
    except Exception:
        pass
    time.sleep(3)


def apply_filters_no_clear(driver, state_names: Optional[list[str]] = None):
    """Select Health Use and states without clearing first (for sites that default to no selection)."""
    if state_names is None:
        state_names = US_50_STATES
    wait = WebDriverWait(driver, 25)
    wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
    time.sleep(2)
    wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "table, [class*='filter'], select, label, a")))
    time.sleep(1)
    _click_checkbox_or_label(driver, "Health Use")
    time.sleep(0.5)
    for state in state_names:
        _click_checkbox_or_label(driver, state)
    time.sleep(0.5)
    for btn in driver.find_elements(By.CSS_SELECTOR, "button, input[type='submit'], a[role='button'], input[type='button']"):
        try:
            t = (btn.text or btn.get_attribute("value") or "").lower()
            if btn.is_displayed() and ("search" in t or "apply" in t or "go" in t or "filter" in t):
                driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
                time.sleep(0.2)
                try:
                    btn.click()
                except Exception:
                    ActionChains(driver).move_to_element(btn).click().perform()
                break
        except Exception:
            continue
    try:
        WebDriverWait(driver, 30).until(
            lambda d: (
                len(d.find_elements(By.CSS_SELECTOR, "a[href*='ID:bill:']")) >= 2
                or "Total Bills:" in (d.page_source or "")
            )
        )
    except Exception:
        pass
    time.sleep(4)


def parse_results(html: str) -> list[dict]:
    """Parse page HTML with BeautifulSoup. Return list of {case_number, title, year} for each law."""
    soup = BeautifulSoup(html, "html.parser")
    rows = []

    for table in soup.find_all("table"):
        thead = table.find("thead")
        header_texts = [th.get_text(strip=True).lower() for th in (thead.find_all(["th", "td"]) if thead else [])]
        tbody = table.find("tbody") or table
        for tr in tbody.find_all("tr"):
            cells = tr.find_all(["td", "th"])
            if len(cells) < 2:
                continue
            row_text = [c.get_text(strip=True) for c in cells]
            # Bill/case number: from link text (e.g. "CA S 903") or first column
            case_number = ""
            for link in tr.find_all("a", href=True):
                href = (link.get("href") or "").lower()
                text = link.get_text(strip=True)
                if "bill" in href or "legislation" in href or "statelaw" in href or (text and len(text) < 30 and any(c.isalpha() and c.isdigit() for c in text)):
                    case_number = text
                    break
            if not case_number and row_text:
                case_number = row_text[0]
            # Skip header rows
            if case_number and case_number.lower() in ("bill number", "year", "title", "author", "state"):
                continue
            # Year — 4-digit 2020–2030
            year = ""
            for part in row_text:
                if part.isdigit() and len(part) == 4 and 2020 <= int(part) <= 2030:
                    year = part
                    break
            # Title — longest text that isn't the bill number or year
            title = ""
            for part in row_text:
                if part and part != case_number and part != year and len(part) > 20:
                    title = part
                    break
            if not title and len(row_text) >= 3:
                candidates = [p for p in row_text if p != case_number and p != year and len(p) > 5]
                title = max(candidates, key=len) if candidates else (" ".join(row_text[2:]) if len(row_text) > 2 else "")
            if case_number or year or title:
                rows.append({
                    "case_number": case_number or "—",
                    "title": title or "—",
                    "year": year or "—",
                    "status": "—",
                })

    # Deduplicate by (case_number, year)
    seen = set()
    unique = []
    for r in rows:
        key = (r["case_number"], r["year"])
        if key not in seen and (r["case_number"] != "—" or r["title"] != "—"):
            seen.add(key)
            unique.append(r)
    return unique


def _parse_status_for_anchor(anchor) -> str:
    """
    Extract the Status value for this specific bill. The HTML has <b>Status:</b> followed by
    the status text (e.g. 'Pending - ASSEMBLY') then <br>. We find the next <b>Status:</b>
    *after* this anchor and take the text that immediately follows it.
    """
    for b in anchor.find_all_next("b"):
        if (b.get_text(strip=True) or "").strip() != "Status:":
            continue
        # Status value is the next sibling(s): may be whitespace then the text
        n = b.next_sibling
        for _ in range(5):
            if n is None:
                return ""
            if getattr(n, "name", None) == "br":
                return ""
            if isinstance(n, str) and n.strip():
                return n.strip()
            n = getattr(n, "next_sibling", None)
        return ""
    return ""


def _is_enacted_or_pending(status: str) -> bool:
    """True if status is Enacted or Pending (including Pending - Carryover, To Governor, etc.)."""
    if not status:
        return False
    s = status.lower()
    if "enacted" in s:
        return True
    if "pending" in s:
        return True
    if "to governor" in s:
        return True
    if "adopted" in s:
        return True
    return False


def parse_ncsl_linklist(html: str) -> list[dict]:
    """
    Parse NCSL StateNet results: every bill link (statenet.com + ID:bill:) in the page.
    Extracts case_number, title, year, status. Keeps only Enacted or Pending; excludes year 2026.
    """
    if "ID:bill:" not in html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    for a in soup.find_all("a", href=True):
        href = a.get("href") or ""
        if "statenet.com" not in href or "ID:bill:" not in href:
            continue
        case_number = " ".join(a.get_text(strip=True).split())
        if not case_number or len(case_number) > 30:
            continue
        year = ""
        parent_div = a.find_parent("div")
        if parent_div:
            div_text = parent_div.get_text(strip=True)
            year_match = re.search(r"20[2-3][0-9]", div_text)
            if year_match:
                year = year_match.group(0)
        # Exclude 2026: only show 2025 and other years
        if year == "2026":
            continue
        title = ""
        if parent_div:
            next_el = parent_div.find_next_sibling("div")
            if next_el and next_el.get("style") and "font-weight" in (next_el.get("style") or ""):
                title = next_el.get_text(strip=True)
            if not title:
                for sib in parent_div.find_next_siblings("div", limit=3):
                    if sib.get("style") and "bold" in (sib.get("style") or ""):
                        title = sib.get_text(strip=True)
                        break
        status = _parse_status_for_anchor(a)
        # Only include Enacted or Pending laws
        if not _is_enacted_or_pending(status):
            continue
        rows.append({
            "case_number": case_number,
            "title": title or "—",
            "year": year or "—",
            "status": status or "—",
        })
    seen = set()
    unique = []
    for r in rows:
        key = (r["case_number"], r["year"])
        if key not in seen:
            seen.add(key)
            unique.append(r)
    return unique


def _parse_results_fallback(html: str) -> list[dict]:
    """Fallback: find any link that looks like a bill number (e.g. CA S 903, AB 123) and its row."""
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    bill_re = re.compile(r"^[A-Z]{2}\s+[A-Z]?\s*\d+", re.I)
    for a in soup.find_all("a", href=True):
        href = a.get("href") or ""
        if "statenet.com" in href and "ID:bill:" in href:
            case_number = " ".join(a.get_text(strip=True).split())
            if not case_number:
                continue
            parent = a.find_parent("div")
            year = ""
            title = ""
            if parent:
                for part in (parent.get_text(strip=True) or "").split():
                    if part.isdigit() and len(part) == 4 and 2020 <= int(part) <= 2030:
                        year = part
                        break
                for sib in parent.find_next_siblings("div", limit=3):
                    if sib.get("style") and "bold" in (sib.get("style") or ""):
                        title = sib.get_text(strip=True)
                        break
            rows.append({"case_number": case_number, "title": title or "—", "year": year or "—", "status": "—"})
            continue
        text = a.get_text(strip=True)
        if not text or len(text) > 40 or not bill_re.search(text):
            continue
        case_number = text
        parent = a.find_parent("tr")
        if not parent:
            continue
        cells = parent.find_all(["td", "th"])
        if len(cells) < 2:
            continue
        row_text = [c.get_text(strip=True) for c in cells]
        year = ""
        for part in row_text:
            if part.isdigit() and len(part) == 4 and 2020 <= int(part) <= 2030:
                year = part
                break
        title = ""
        for part in row_text:
            if part != case_number and part != year and len(part) > 15:
                title = part
                break
        if not title and len(row_text) >= 3:
            title = " ".join(p for p in row_text[2:] if p != case_number and p != year)
        rows.append({"case_number": case_number, "title": title or "—", "year": year or "—", "status": "—"})
    seen = set()
    unique = []
    for r in rows:
        key = (r["case_number"], r["year"])
        if key not in seen:
            seen.add(key)
            unique.append(r)
    return unique


def _get_results_html(driver) -> str:
    """Get HTML that contains the results table (main page or iframe)."""
    html = driver.page_source
    # If main page has a table with data rows, use it
    if "table" in html and ("tbody" in html or "CA S" in html or "Bill Number" in html):
        return html
    # Try iframes (StateNet sometimes loads table in iframe)
    try:
        for frame in driver.find_elements(By.TAG_NAME, "iframe"):
            try:
                driver.switch_to.frame(frame)
                frame_html = driver.page_source
                if "table" in frame_html and ("tbody" in frame_html or "CA S" in frame_html or "Bill" in frame_html):
                    driver.switch_to.default_content()
                    return frame_html
            except Exception:
                pass
            finally:
                try:
                    driver.switch_to.default_content()
                except Exception:
                    pass
    except Exception:
        pass
    return html


def _save_results_html(html: str) -> None:
    """Save scraped page HTML so we can parse from file and display accurate laws. Updates every scrape."""
    try:
        RESULTS_HTML_FILE.write_text(html or "", encoding="utf-8")
    except Exception:
        pass


def _load_results_from_file() -> list[dict]:
    """Parse and return all laws from the saved ncsl_results.html file (source of truth)."""
    if not RESULTS_HTML_FILE.exists():
        return []
    try:
        content = RESULTS_HTML_FILE.read_text(encoding="utf-8")
        results = parse_ncsl_linklist(content)
        if results:
            return results
        results = parse_results(content)
        if results:
            return results
        return _parse_results_fallback(content)
    except Exception:
        return []


def scrape_health_use_states(
    state_names: Optional[list[str]] = None,
    headless: bool = True,
) -> list[dict]:
    """
    Load NCSL page, select Topic=Health Use and given states (default all 50),
    submit, then parse table with BeautifulSoup.
    Returns list of {"case_number", "title", "year"}.
    """
    if not HAS_SELENIUM:
        raise RuntimeError(
            "Selenium is required. Run this in your terminal (use the Python that runs the app):  "
            "%s -m pip install selenium" % sys.executable
        )
    if state_names is None:
        state_names = US_50_STATES
    driver = get_driver(headless=headless)
    try:
        driver.get(URL)
        apply_filters(driver, state_names=state_names)
        html = _get_results_html(driver)
        # Always save to file so display matches the .html file (updates every scrape)
        _save_results_html(html)
        # Parse from the saved file so we display ALL laws that are in the file
        results = _load_results_from_file()
        if results:
            return results
        results = parse_ncsl_linklist(html)
        if not results:
            results = parse_results(html)
        if not results:
            results = _parse_results_fallback(html)
        if not results:
            driver.get(URL)
            time.sleep(2)
            apply_filters_no_clear(driver, state_names=state_names)
            html = _get_results_html(driver)
            _save_results_html(html)
            results = _load_results_from_file()
            if not results:
                results = parse_ncsl_linklist(html)
            if not results:
                results = parse_results(html)
            if not results:
                results = _parse_results_fallback(html)
        return results
    finally:
        driver.quit()
