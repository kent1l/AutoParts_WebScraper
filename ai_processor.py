import os
import json
from typing import Tuple

# --- API Client Imports & Configuration ---

# Try to import ollama (local LLM).
try:
    import ollama
except ImportError:
    ollama = None
    print("Warning: 'ollama' library not found. Local LLM calls will be skipped.")

# Try to import Google Generative AI client (Gemini).
try:
    import google.generativeai as genai
except ImportError:
    genai = None
    print("Warning: 'google-generativeai' library not found. Gemini fallback will be skipped.")

# OpenAI client is configured directly.
import openai

# --- API Key Setup ---

# Load environment variables from a .env file if python-dotenv is available
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Configure OpenAI API Key and instantiate the client
try:
    openai_api_key = os.getenv("OPENAI_API_KEY")
    if not openai_api_key:
        raise EnvironmentError("FATAL: OPENAI_API_KEY environment variable not set.")
    # Instantiate the client with the new v1.x.x syntax
    openai_client = openai.OpenAI(api_key=openai_api_key)
except Exception as e:
    print(f"Error configuring OpenAI client: {e}")
    openai_client = None


# Configure Gemini API Key
GEMINI_CONFIGURED = False
if genai:
    try:
        gemini_api_key = os.getenv("GOOGLE_API_KEY")
        if gemini_api_key:
            genai.configure(api_key=gemini_api_key)
            GEMINI_CONFIGURED = True
        else:
            print("Warning: GOOGLE_API_KEY environment variable not set. Gemini fallback will be skipped.")
    except Exception as e:
        print(f"Warning: Error configuring Gemini API, it will be skipped. Details: {e}")

# --- Private Helper Functions for API Calls ---

def _call_ollama(model: str, prompt: str) -> str:
    """Calls local Ollama LLM and requests JSON-formatted output."""
    if not ollama:
        return ""
    try:
        response = ollama.chat(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            options={"format": "json"}
        )
        return response['message']['content']
    except Exception as e:
        print(f"Ollama error: {e}")
        return ""

def _call_gemini(prompt: str) -> str:
    """Calls Google Gemini and requests JSON-formatted output."""
    if not GEMINI_CONFIGURED:
        return ""
    try:
        generation_config = {"response_mime_type": "application/json"}
        # CORRECTED MODEL NAME TO USE THE FREE TIER MODEL
        model = genai.GenerativeModel('gemini-1.5-flash-latest', generation_config=generation_config)
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        print(f"Gemini API error: {e}")
        return ""

def _call_openai(system_prompt: str, user_prompt: str) -> str:
    """Calls OpenAI ChatCompletion using the new v1.x.x client."""
    if not openai_client:
        return ""
    try:
        # UPDATED SYNTAX FOR OPENAI >= 1.0.0
        response = openai_client.chat.completions.create(
            model="gpt-4-turbo",
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.1,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"OpenAI API error: {e}")
        return ""

def _parse_llm_response(content: str, expected_key: str) -> Tuple[str, str]:
    """
    Safely parses a JSON string from an LLM, handles errors, and extracts values.
    """
    if not content:
        return "", "Low"

    try:
        parsed = json.loads(content)
        value = parsed.get(expected_key, '')
        confidence = parsed.get('confidence', 'Low')
        return str(value).strip(), str(confidence).strip()
    except (json.JSONDecodeError, TypeError):
        start = content.find('{')
        end = content.rfind('}')
        if start != -1 and end != -1 and end > start:
            try:
                clean_content = content[start:end+1]
                parsed = json.loads(clean_content)
                value = parsed.get(expected_key, '')
                confidence = parsed.get('confidence', 'Low')
                return str(value).strip(), str(confidence).strip()
            except (json.JSONDecodeError, TypeError):
                print("Failed to parse extracted JSON from model output.")
                return "", "Low"
    
    print("No valid JSON object found in model output.")
    return "", "Low"


# --- Public Extraction Functions ---

def extract_detail_from_text(raw_text: str, group_name: str) -> Tuple[str, str]:
    """
    Extracts product detail using a 3-tier AI fallback system: Ollama -> Gemini -> OpenAI.
    """
    system_prompt = "You are an expert data extraction API. Your response must be a single, valid JSON object with two keys: 'detail' and 'confidence'."
    user_prompt = (
        f"Analyze the text for a '{group_name}'. Extract the specifications into the 'detail' key. "
        "In the 'confidence' key, provide a score: 'High' if the text contains explicit specifications, "
        "'Medium' if inferred, and 'Low' if ambiguous. Respond ONLY with the JSON object.\n\nText:\n" + raw_text
    )

    # Tiered attempt: Ollama -> Gemini -> OpenAI
    content = _call_ollama('llama3', user_prompt)
    if not content:
        content = _call_gemini(user_prompt)
    if not content:
        content = _call_openai(system_prompt, user_prompt)

    return _parse_llm_response(content, 'detail')


def extract_part_number_from_text(raw_text: str, brand_name: str, group_name: str) -> Tuple[str, str]:
    """
    Extracts a part number using a 3-tier AI fallback system: Ollama -> Gemini -> OpenAI.
    """
    system_prompt = "You are an expert data extraction API. Your response must be a single, valid JSON object with two keys: 'part_number' and 'confidence'."
    user_prompt = (
        f"Analyze the following text for a '{brand_name}' product in the '{group_name}' category. "
        "Find the most likely manufacturer part number. In the 'confidence' key, provide a score: "
        "'High' if the part number is explicitly stated, 'Medium' if inferred, and 'Low' if ambiguous. "
        "Respond ONLY with the JSON object.\n\nText:\n" + raw_text
    )

    # Tiered attempt: Ollama -> Gemini -> OpenAI
    content = _call_ollama('llama3', user_prompt)
    if not content:
        content = _call_gemini(user_prompt)
    if not content:
        content = _call_openai(system_prompt, user_prompt)

    return _parse_llm_response(content, 'part_number')
