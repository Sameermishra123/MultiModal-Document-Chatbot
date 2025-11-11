import os
from dotenv import load_dotenv
from groq import Groq
import asyncio
import logging
from typing import Tuple

# Load .env variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - [LLM] - %(message)s")

# Initialize Groq client
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

# Default model name
DEFAULT_MODEL = "llama-3.3-70b-versatile"

# -------------------------------------------------------------
# 💬 Casual Conversation Detection
# -------------------------------------------------------------
def is_casual_conversation(query: str) -> Tuple[bool, str]:
    query_lower = query.lower().strip()

    greetings = ['hi', 'hello', 'hey', 'hii', 'hola', 'greetings', 'good morning',
                 'good afternoon', 'good evening', 'yo', 'sup', "what's up", 'whats up']
    if any(query_lower == g or query_lower.startswith(g + ' ') for g in greetings):
        return True, "Hello! 👋 I'm Veritas — your AI document assistant. Upload a PDF, and I'll help you analyze it!"

    farewells = ['bye', 'goodbye', 'see you', 'farewell', 'catch you later', 'talk to you later', 'ttyl', 'take care']
    if any(query_lower == f or query_lower.startswith(f) for f in farewells):
        return True, "Goodbye! 👋 Come back anytime if you need more insights from your documents."

    if any(word in query_lower for word in ['thank', 'thanks', 'appreciate']):
        return True, "You're welcome! 😊 Happy to help — want me to summarize or extract something?"

    if any(phrase in query_lower for phrase in ['how are you', 'how r u', "how's it going", "whats up"]):
        return True, "I'm doing great, thank you! 😊 Ready to analyze your documents anytime."

    if any(phrase in query_lower for phrase in ['who are you', 'what are you', 'your name']):
        return True, "I'm **Veritas**, your AI assistant for document understanding 📄🤖 — I can analyze PDFs, read charts, and answer context-aware questions!"

    if any(phrase in query_lower for phrase in ['help', 'what can you do', 'how to use']):
        return True, "Sure! 💡 Upload a document, then ask things like:\n• 'Summarize page 3'\n• 'Explain the chart on page 2'\n• 'Find insights from this report'"

    if query_lower in ['ok', 'okay', 'cool', 'nice', 'alright', 'got it', 'k']:
        return True, "👍 Great! Let me know when you’re ready to continue."

    return False, None

# -------------------------------------------------------------
# 🧠 Build Chat Messages
# -------------------------------------------------------------
def _build_messages(query: str, context: str, chat_history: list):
    """Constructs the full prompt sequence for Groq LLM."""
    system_prompt = (
        "You are **Veritas**, a multimodal document analysis assistant. "
        "Your tone is professional yet friendly, with clear and concise explanations.\n\n"
        "You can interpret both text and visual context from uploaded PDFs.\n\n"
        "INSTRUCTIONS:\n"
        "- Prioritize the provided document context over assumptions.\n"
        "- If the query is 'summarize', generate a concise, professional summary.\n"
        "- Cite page numbers if possible.\n"
        "- Be conversational but factual.\n"
        "- Mention when you use chart or table information.\n"
        "- Keep answers under 6 sentences unless summarizing the whole document.\n"
    )

    # 🧠 Improved user prompt (explicit RAG context)
    user_prompt = f"""
Below is the document content you can use to answer accurately:

--- DOCUMENT CONTEXT ---
{context if context.strip() else 'No relevant content found.'}
--- END CONTEXT ---

User Query: {query}
"""

    cleaned_history = []
    for msg in chat_history:
        cleaned_msg = msg.copy()
        if cleaned_msg.get("role") == "bot":
            cleaned_msg["role"] = "assistant"
        cleaned_history.append(cleaned_msg)

    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(cleaned_history)
    messages.append({"role": "user", "content": user_prompt})
    return messages

# -------------------------------------------------------------
# ⚡ Streaming Response
# -------------------------------------------------------------
async def get_chat_response_streaming(query: str, context: str, chat_history: list = []):
    """Streams Groq response asynchronously."""
    messages = _build_messages(query, context, chat_history)

    try:
        chat_completion = client.chat.completions.create(
            messages=messages,
            model=DEFAULT_MODEL,
            temperature=0.3,
            stream=True,
        )

        buffer = ""
        for chunk in chat_completion:
            content = chunk.choices[0].delta.content or ""
            if content:
                buffer += content
                words = buffer.split(' ')
                if len(words) > 1:
                    for word in words[:-1]:
                        yield word + ' '
                        await asyncio.sleep(0.015)  # slightly faster streaming
                    buffer = words[-1]
        if buffer:
            yield buffer

    except Exception as e:
        logging.error(f"Groq Streaming Error: {e}")
        yield "😔 I'm having trouble connecting to the LLM. Please try again shortly."

# -------------------------------------------------------------
# 💬 Non-Streaming Response
# -------------------------------------------------------------
async def get_chat_response_non_streaming(query: str, context: str, chat_history: list = []):
    """Generates full response without streaming."""
    messages = _build_messages(query, context, chat_history)

    try:
        chat_completion = client.chat.completions.create(
            messages=messages,
            model=DEFAULT_MODEL,
            temperature=0.3,
            stream=False,
        )
        return chat_completion.choices[0].message.content

    except Exception as e:
        logging.error(f"Groq Non-Streaming Error: {e}")
        return "😔 I couldn't connect to the Groq model. Please try again in a bit."

# -------------------------------------------------------------
# 🎯 Unified Entry Point
# -------------------------------------------------------------
def get_chat_response(query: str, context: str, chat_history: list = [], stream: bool = False):
    """Main entry — returns appropriate handler."""
    if stream:
        return get_chat_response_streaming(query, context, chat_history)
    else:
        return get_chat_response_non_streaming(query, context, chat_history)
