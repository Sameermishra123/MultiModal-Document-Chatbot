# backend/vlm_handler.py
import os
import logging
from PIL import Image
import google.generativeai as genai
from dotenv import load_dotenv

# ---------------------------------------------------------------------
# ⚙️ Setup
# ---------------------------------------------------------------------
load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s - [VLM] - %(message)s")

API_KEY = os.getenv("GOOGLE_API_KEY")
if not API_KEY:
    raise ValueError("❌ GOOGLE_API_KEY not found in .env file!")

try:
    genai.configure(api_key=API_KEY)
    available_models = [m.name for m in genai.list_models() if "generateContent" in m.supported_generation_methods]
    logging.info(f"Available Gemini models: {available_models}")
except Exception as e:
    logging.error(f"Failed to list Gemini models: {e}")
    available_models = []

# Prefer latest flash or pro-vision model
MODEL_NAME = "gemini-2.0-flash" if "gemini-2.0-flash" in available_models else "gemini-1.5-pro"
model = genai.GenerativeModel(MODEL_NAME)

logging.info(f"✅ Gemini Vision model configured: {MODEL_NAME}")

# ---------------------------------------------------------------------
# 🧠 Visual Query Detection
# ---------------------------------------------------------------------
def is_visual_query(query: str) -> bool:
    """Detects if the user query involves visual or quantitative analysis."""
    visual_keywords = [
        "graph", "chart", "image", "picture", "figure", "diagram", "table",
        "plot", "visualization", "shows", "display", "illustrate", "depict",
        "photo", "drawing", "screenshot", "visual", "exhibit", "pie chart", "bar chart",
        "line graph", "value", "number", "score", "rating", "percentage", "trend",
        "scale", "compare", "comparison", "data", "statistics", "metric"
    ]
    q = query.lower()
    result = any(word in q for word in visual_keywords)
    logging.info(f"[VLM] Visual query check: {query} → {result}")
    return result

# ---------------------------------------------------------------------
# 🧩 Query Image with Gemini Vision
# ---------------------------------------------------------------------
def query_image_with_vlm(image_path: str, question: str) -> str:
    """Answers a specific question about an image (e.g., chart, diagram, photo)."""
    if not os.path.exists(image_path):
        logging.error(f"Image not found: {image_path}")
        return "Image not found."

    try:
        with Image.open(image_path) as img:
            logging.info(f"Processing image {image_path} ({img.size[0]}x{img.size[1]})")

            # Specialized prompt for chart-like questions
            if any(x in question.lower() for x in ["chart", "graph", "bar", "trend", "value", "score", "rating"]):
                prompt = f"""
                Analyze this chart or graph and answer precisely:
                Question: {question}

                Be specific:
                - Read exact numerical values or percentages.
                - Mention axis labels and categories.
                - Provide structured bullet points where possible.
                """
            else:
                prompt = f"""
                Analyze this image and answer:
                Question: {question}

                Focus on describing key details, patterns, or content shown.
                """

            logging.info("Sending query to Gemini Vision model...")
            response = model.generate_content(
                [prompt, img],
                safety_settings=[
                    {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
                    {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
                    {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
                    {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"},
                ]
            )

            if response and hasattr(response, "text") and response.text:
                answer = response.text.strip()
                logging.info(f"✅ VLM response received ({len(answer)} chars)")
                return answer
            else:
                logging.warning("No valid text in Gemini response.")
                return "Could not extract information from the image."

    except Exception as e:
        err_msg = str(e)
        if "blocked" in err_msg.lower() or "safety" in err_msg.lower():
            logging.warning("Content blocked by Gemini safety filters.")
            return "Content blocked by Gemini’s safety filters."
        logging.error(f"Error querying Gemini Vision: {e}")
        return f"Error processing image: {e}"

# ---------------------------------------------------------------------
# 📊 Comprehensive Chart Analysis
# ---------------------------------------------------------------------
def analyze_chart_comprehensively(image_path: str, original_question: str = None) -> str:
    """Performs a deep extraction of chart data and structure."""
    if not os.path.exists(image_path):
        return "Image not found."

    try:
        with Image.open(image_path) as img:
            logging.info(f"Comprehensively analyzing chart: {image_path}")

            comprehensive_prompt = f"""
            Provide a complete, structured analysis of this chart.

            Include:
            1️⃣ Title/Topic — what does this chart represent?
            2️⃣ Type of chart — bar, pie, line, etc.
            3️⃣ Categories and exact values — list each category and number.
            4️⃣ Scale or units — min, max, and interval values.
            5️⃣ Insights — trends, patterns, or outliers.

            Be numeric and specific, not vague.
            """

            if original_question:
                comprehensive_prompt += f"\nUser question: {original_question}"

            response = model.generate_content(
                [comprehensive_prompt, img],
                safety_settings=[
                    {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
                    {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
                    {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
                    {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"},
                ]
            )

            if response and hasattr(response, "text") and response.text:
                text = response.text.strip()
                logging.info(f"✅ Comprehensive analysis complete ({len(text)} chars)")
                return text
            else:
                logging.warning("No text in comprehensive response.")
                return "Could not analyze chart comprehensively."

    except Exception as e:
        logging.error(f"Error in comprehensive analysis: {e}")
        return f"Error analyzing chart: {e}"

# ---------------------------------------------------------------------
# 🖼️ Image Description for Indexing
# ---------------------------------------------------------------------
def generate_image_description(image_path: str) -> str:
    """Generates a short descriptive summary of image content."""
    if not os.path.exists(image_path):
        return "Visual content."

    try:
        with Image.open(image_path) as img:
            prompt = """
            Briefly describe this image:
            - Type of visual (chart, table, text, diagram)
            - Subject or topic
            - Key elements
            Limit to 2–3 sentences.
            """
            response = model.generate_content([prompt, img])
            if response and hasattr(response, "text") and response.text:
                return response.text.strip()
            return "Visual content."

    except Exception as e:
        logging.error(f"Error generating image description: {e}")
        return "Visual content."
