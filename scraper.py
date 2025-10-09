import time
from typing import Optional
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

def search_product_info(
    brand_name: str,
    group_name: str,
    part_number: Optional[str] = None,
    detail: Optional[str] = None,
) -> str:
    """
    Searches directly on Shopee.ph for product information.
    """
    search_term = ""
    relevance_token = ""
    if part_number:
        search_term = f"{brand_name} {part_number}"
        relevance_token = part_number
    elif detail:
        search_term = f"{brand_name} {detail}"
        relevance_token = detail
    else:
        return ""

    # URL-encode the search term for the Shopee URL using %20 as separator
    encoded_search_term = search_term.replace(' ', '%20')
    shopee_url = f"https://shopee.ph/search?keyword={encoded_search_term}"

    print(f"  > Starting Shopee search for: '{search_term}'")
    print(f"  > Navigating to: {shopee_url}")

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/98.0.4758.102 Safari/537.36"
            )
            page = context.new_page()

            page.goto(shopee_url, timeout=30000)
            time.sleep(3) # Wait for the page to settle

            # Locator for the first product link on the Shopee search results page
            first_product_locator = page.locator('a[data-sqe="link"]').first
            
            if first_product_locator.count() > 0:
                print("  > Found product results. Clicking the first one.")
                first_product_locator.click()
                
                # Wait for navigation to the product page to complete
                page.wait_for_load_state("domcontentloaded", timeout=25000)
                time.sleep(3)

                # Scrape the text from the product detail page
                body_text = page.locator("body").inner_text(timeout=10000)
                
                if relevance_token and relevance_token.lower() in body_text.lower() and len(body_text) > 150:
                    print("  > Found relevant information on the product page.")
                    browser.close()
                    return body_text
                else:
                    print("  > Product page content did not seem relevant.")
            else:
                print("  > No product results found on Shopee for this search.")
                page.screenshot(path="debug_shopee_no_results.png")
                print("  > Screenshot saved to debug_shopee_no_results.png")

            browser.close()
    except PlaywrightTimeoutError:
        print(f"  > Timeout during Shopee search.")
    except Exception as e:
        print(f"  > An unexpected error occurred: {e}")

    return ""

if __name__ == "__main__":
    # Simple demo call
    result = search_product_info(brand_name="SEIKEN", group_name="RUBBER CUP", part_number="47575")
    if result:
        print("\nScraped text (first 1000 chars):\n")
        print(result[:1000])
    else:
        print("\nNo text extracted or an error occurred.")

#test
