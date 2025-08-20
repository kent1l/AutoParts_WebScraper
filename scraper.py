import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
from urllib.parse import quote_plus
from typing import Optional


def search_product_details(part_number: str, brand_name: str) -> str:
    """
    Search online sources for product specifications and return the raw descriptive text.

    This function automates a headless browser using Playwright to:
      - perform a Google search for "{brand_name} {part_number} specifications",
      - click the first organic search result (best-effort),
      - wait for the product page to load,
      - extract and return all visible text from the page <body>.

    Args:
        part_number (str): The part number to search for.
        brand_name (str): The brand name associated with the part.

    Returns:
        str: Raw descriptive text extracted from the product page body. Returns an empty
             string on any error (navigation/selectors/timeouts, etc.).
    """

    query = f"{brand_name} {part_number} specifications"
    search_url = "https://www.google.com/search?q=" + quote_plus(query)

    browser = None
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            # Use a reasonable default timeout for navigation and selectors
            page.set_default_timeout(20000)

            try:
                page.goto(search_url, wait_until="domcontentloaded")
            except PlaywrightTimeoutError:
                return ""

            # Try to find and click the first organic search result (h3 inside a result link)
            clicked = False
            try:
                # Primary selector: results inside the #search container
                page.wait_for_selector("div#search a:has(h3)", timeout=10000)
                first = page.locator("div#search a:has(h3)").first
                first.click()
                clicked = True
            except Exception:
                # Fallback: any <a> that has an <h3>
                try:
                    page.wait_for_selector("a:has(h3)", timeout=8000)
                    page.locator("a:has(h3)").first.click()
                    clicked = True
                except Exception:
                    # Another fallback: click the first result link in search results
                    try:
                        page.wait_for_selector("div#search a", timeout=8000)
                        page.locator("div#search a").first.click()
                        clicked = True
                    except Exception:
                        clicked = False

            if not clicked:
                return ""

            # Wait for the product page to finish loading (best-effort)
            try:
                page.wait_for_load_state("networkidle", timeout=20000)
            except Exception:
                # continue even if networkidle isn't reached
                pass

            # Extract visible text from the page body
            try:
                body_text = page.locator("body").inner_text()
            except Exception:
                body_text = ""

            return body_text.strip()

    except Exception:
        # Any unexpected error -> return empty string
        return ""
    finally:
        if browser:
            try:
                browser.close()
            except Exception:
                pass


if __name__ == "__main__":
    result = search_product_details(part_number="I3708", brand_name="MUSASHI")
    if result:
        print("Scraped text (first 2000 chars):\n")
        print(result[:2000])
    else:
        print("No text extracted or an error occurred.")
