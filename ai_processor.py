import os
from pathlib import Path
import openai
import json
from typing import Optional, Tuple

# Load environment variables from a .env file if present
try:
    from dotenv import load_dotenv
    # Prefer a .env located next to this file or in the repo root
    env_path = Path(__file__).with_name('.env')
    if not env_path.exists():
        # fallback to repository root .env
        env_path = Path.cwd() / '.env'
    load_dotenv(dotenv_path=env_path, override=False)
except Exception:
    # If python-dotenv is not installed, we continue — environment vars may be set externally
    pass

# Load API key from environment
openai.api_key = os.getenv("OPENAI_API_KEY")
if openai.api_key is None:
    print("Error: OPENAI_API_KEY environment variable not set. Please set it (e.g. in a .env file) and retry.")
    raise EnvironmentError("Missing OPENAI_API_KEY")


def extract_product_details(raw_text: str, group_name: str) -> Tuple[str, str]:
    """
    Send raw scraped text to OpenAI and return a tuple (detail, confidence).

    The function instructs the model to respond with a single valid JSON object
    containing two keys: 'detail' and 'confidence'. It parses that JSON and returns
    the values. On any error (API or parsing), it returns ("", "Low").

    Args:
        raw_text: Raw textual content from the scraped product page.
        group_name: Product group/category (e.g., 'OIL SEAL') to provide context for extraction.

    Returns:
        A tuple of (detail, confidence). Confidence is one of: 'High', 'Medium', 'Low'.
    """

    system_prompt = (
        "You are an expert data extraction API. Your response must be a single, valid JSON object "
        "with no additional commentary. The JSON object must contain two keys: 'detail' and 'confidence'."
    )

    user_prompt = (
        f"Analyze the text for a '{group_name}'. Extract the specifications into the 'detail' key. "
        "In the 'confidence' key, provide a score: 'High' if the text contains explicit specifications, "
        "'Medium' if the specifications are inferred, and 'Low' if the text is ambiguous or irrelevant. "
        "Respond ONLY with the JSON object.\n\nText:\n" + raw_text
    )

    try:
        response = openai.ChatCompletion.create(
            model="gpt-4",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.1,
            max_tokens=512,
        )

        content = response.choices[0].message.content.strip()

        # Remove code fencing if present
        if content.startswith("```"):
            # find the last fence
            parts = content.split("```")
            # take the middle part(s)
            if len(parts) >= 2:
                # join any in-between parts
                content = "\n".join(parts[1:-1]) if len(parts) > 2 else parts[1]
            else:
                content = content.strip('`\n')

        # As a fallback, try to locate the first JSON object in the text
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError:
            # attempt to extract substring between first '{' and last '}'
            start = content.find('{')
            end = content.rfind('}')
            if start != -1 and end != -1 and end > start:
                try:
                    parsed = json.loads(content[start:end+1])
                except Exception:
                    print("Failed to parse JSON from model output.")
                    return ("", "Low")
            else:
                print("No JSON object found in model output.")
                return ("", "Low")

        # Extract expected keys safely
        detail = parsed.get('detail', '') if isinstance(parsed, dict) else ''
        confidence = parsed.get('confidence', 'Low') if isinstance(parsed, dict) else 'Low'

        # Normalize confidence
        if confidence not in ('High', 'Medium', 'Low'):
            confidence = str(confidence)

        return (str(detail).strip(), str(confidence).strip())

    except Exception as e:
        print(f"OpenAI API or parsing error: {e}")
        return ("", "Low")
