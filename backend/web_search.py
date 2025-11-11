# backend/web_search.py
import os
import json
import logging
import requests
from dotenv import load_dotenv

# ---------------------------------------------------------------------
# ⚙️ Setup
# ---------------------------------------------------------------------
load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s - [WEB] - %(message)s")

SERPER_API_KEY = os.getenv("SERPER_API_KEY")
if not SERPER_API_KEY:
    logging.warning("⚠️ SERPER_API_KEY not found in .env file. Web search disabled.")

# ---------------------------------------------------------------------
# 🌐 Web Search Function
# ---------------------------------------------------------------------
def search_web(query: str, max_results: int = 5) -> str:
    """
    Performs a web search using the Serper API (Google Search JSON API).
    Returns a formatted string with top organic results.
    """
    if not SERPER_API_KEY:
        return ""

    url = "https://google.serper.dev/search"
    payload = json.dumps({"q": query})
    headers = {
        "X-API-KEY": SERPER_API_KEY,
        "Content-Type": "application/json",
        "User-Agent": "Veritas-AI-Search-Agent"
    }

    try:
        logging.info(f"Searching web for query: {query}")
        response = requests.post(url, headers=headers, data=payload, timeout=10)
        response.raise_for_status()
        search_results = response.json()

        organic = search_results.get("organic", [])
        if not organic:
            logging.info("No organic results found.")
            return ""

        formatted_results = []
        for result in organic[:max_results]:
            title = result.get("title", "N/A").strip()
            link = result.get("link", "N/A").strip()
            snippet = result.get("snippet", "N/A").strip()

            # Truncate overly long snippets for LLM efficiency
            if len(snippet) > 400:
                snippet = snippet[:400] + "..."

            formatted_results.append(
                f"Title: {title}\nLink: {link}\nSnippet: {snippet}"
            )

        formatted_text = "\n\n---\n\n".join(formatted_results)
        logging.info(f"✅ Web search returned {len(formatted_results)} results.")
        return formatted_text

    except requests.exceptions.Timeout:
        logging.error("Web search request timed out.")
        return ""
    except requests.exceptions.RequestException as e:
        logging.error(f"Error during web search: {e}")
        return ""
