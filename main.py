import time
from typing import Optional

import pandas as pd

from scraper import search_product_details
from ai_processor import extract_product_details


def analyze_data(filepath: str) -> None:
    """
    Load a CSV file, print basic analysis, and run the scraper on a small test sample.

    The function will:
      - load the CSV at `filepath` into a pandas DataFrame (handles FileNotFoundError),
      - print DataFrame info, descriptive stats, and missing-value counts,
      - select rows where the 'detail' column is null/empty,
      - take the first 5 of those rows and call `search_product_details` for each,
      - print the part being processed and the first chunk of raw scraped text.

    Args:
        filepath: Relative or absolute path to the CSV file.
    """

    try:
        df = pd.read_csv(filepath)
    except FileNotFoundError:
        print(f"File not found: {filepath}")
        return
    except Exception as e:
        print(f"Error reading file: {e}")
        return

    print("DataFrame Info:")
    print(df.info())
    print("\nDescriptive Statistics:")
    print(df.describe(include='all'))
    print("\nMissing Values:")
    print(df.isnull().sum())

    # Select rows where 'detail' is null or empty
    df_missing = df[df['detail'].isnull() | df['detail'].astype(str).str.strip().eq('')]

    # Queue for rows that need manual review
    review_queue = []

    if df_missing.empty:
        print("\nNo rows with missing 'detail' found.")
        return

    sample = df_missing.head(5)
    print(f"\nTesting scraper on first {len(sample)} rows with missing 'detail':")

    for i, (idx, row) in enumerate(sample.iterrows(), start=1):
        part_numbers = str(row.get('part_numbers', ''))
        brand_name = str(row.get('brand_name', ''))

        # If part_numbers contains multiple values separated by ';', use the first as the primary search term
        part_number = part_numbers.split(';')[0].strip() if part_numbers else ''

        print(f"\n[{i}] Processing part_number='{part_number}', brand_name='{brand_name}'")
        scraped_text = search_product_details(part_number=part_number, brand_name=brand_name)

        # Prepare report
        print("\n--- REPORT ---")
        print(f"Part Number: {part_number}")

        if not scraped_text:
            print("Raw scraped text: <no text extracted or error>")
            print("Structured detail: <skipped>")
            print("---------------\n")
            time.sleep(2)
            continue

        # Show raw scraped text (truncated)
        print("Raw scraped text (truncated to 1000 chars):\n")
        print(scraped_text[:1000])

        # Pass raw text to AI for structured extraction
        structured_detail, confidence = extract_product_details(raw_text=scraped_text, group_name=str(row.get('group_name', '')))

        print("\nStructured detail from AI:")
        print(f"Detail: {structured_detail if structured_detail else '<no structured detail returned>'}")
        print(f"Confidence: {confidence}")

        # Routing logic based on confidence
        if confidence in ("High", "Medium") and structured_detail:
            # Update the main DataFrame in memory
            df.loc[idx, 'detail'] = structured_detail
            print("Updated DataFrame in memory with structured detail.")
        else:
            # Add original row data plus index to review queue for manual verification
            row_dict = row.to_dict()
            row_dict['original_index'] = idx
            review_queue.append(row_dict)
            print("Added row to review queue for manual verification.")

        print("---------------\n")

        # Be polite to remote servers
        time.sleep(2)


if __name__ == "__main__":
    analyze_data("ImportReady+Price.csv")