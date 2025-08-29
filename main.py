import time
from typing import Optional

try:
    import pandas as pd
except ModuleNotFoundError:
    print("Missing dependency: 'pandas' is not installed.\nPlease create/activate your virtualenv and run: pip install -r requirements.txt\nOr install pandas directly: pip install pandas")
    raise

from scraper import search_product_info
from ai_processor import extract_detail_from_text, extract_part_number_from_text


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

    # Identify rows to fill
    rows_to_fill_detail = df[df['detail'].isnull() | df['detail'].astype(str).str.strip().eq('')]
    rows_to_fill_part_number = df[df['part_numbers'].isnull() | df['part_numbers'].astype(str).str.strip().eq('')]

    successfully_fetched_rows = []

    # Process filling detail where part_numbers exist
    print(f"\nProcessing {len(rows_to_fill_detail)} rows to fill 'detail' using part_numbers...")
    for idx, row in rows_to_fill_detail.iterrows():
        part_numbers = str(row.get('part_numbers', ''))
        brand_name = str(row.get('brand_name', ''))
        group_name = str(row.get('group_name', ''))

        part_number = part_numbers.split(';')[0].strip() if part_numbers else None
        if not part_number:
            continue

        print(f"\nProcessing index {idx} - part_number={part_number}")
        scraped_text = search_product_info(brand_name=brand_name, group_name=group_name, part_number=part_number)
        if not scraped_text:
            print("No text found on trusted sites for this part.")
            continue

        detail, confidence = extract_detail_from_text(raw_text=scraped_text, group_name=group_name)
        print(f"Extracted detail='{detail}' (confidence={confidence})")

        if confidence in ("High", "Medium") and detail:
            row_copy = row.to_dict()
            row_copy['detail'] = detail
            row_copy['confidence'] = confidence
            successfully_fetched_rows.append(row_copy)
            print("Row added to successfully_fetched_rows.")

        time.sleep(2)

    # Process filling part_numbers where detail exists
    print(f"\nProcessing {len(rows_to_fill_part_number)} rows to fill 'part_numbers' using detail...")
    for idx, row in rows_to_fill_part_number.iterrows():
        detail_val = str(row.get('detail', ''))
        brand_name = str(row.get('brand_name', ''))
        group_name = str(row.get('group_name', ''))

        if not detail_val or detail_val.strip() == '':
            continue

        print(f"\nProcessing index {idx} - detail={detail_val}")
        scraped_text = search_product_info(brand_name=brand_name, group_name=group_name, detail=detail_val)
        if not scraped_text:
            print("No text found on trusted sites for this detail.")
            continue

        part_number, confidence = extract_part_number_from_text(raw_text=scraped_text, brand_name=brand_name, group_name=group_name)
        print(f"Extracted part_number='{part_number}' (confidence={confidence})")

        if confidence in ("High", "Medium") and part_number:
            row_copy = row.to_dict()
            row_copy['part_numbers'] = part_number
            row_copy['confidence'] = confidence
            successfully_fetched_rows.append(row_copy)
            print("Row added to successfully_fetched_rows.")

        time.sleep(2)

    # Finalize and save fetched rows
    if successfully_fetched_rows:
        fetched_df = pd.DataFrame(successfully_fetched_rows)
        fetched_df.to_csv('fetched_rows.csv', index=False)
        print(f"\nSaved {len(fetched_df)} successfully enriched rows to fetched_rows.csv")
    else:
        print("\nNo rows were successfully enriched.")


if __name__ == "__main__":
    analyze_data("ImportReady+Price.csv")