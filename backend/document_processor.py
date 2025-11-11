import fitz  # PyMuPDF
import os
import pandas as pd
import json
from langchain.text_splitter import RecursiveCharacterTextSplitter
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s - [PROCESSOR] - %(message)s")

def process_pdf(file_path: str):
    """
    Extracts text from each page of a PDF. 
    If a page contains images, saves a snapshot and marks chunks as visual.
    """
    print(f"📄 Processing PDF: {file_path}")

    image_dir = os.path.join(os.path.dirname(file_path), "images")
    if not os.path.exists(image_dir):
        os.makedirs(image_dir)

    doc = fitz.open(file_path)
    chunks_with_metadata = []

    for page_num, page in enumerate(doc):
        page_text = page.get_text()
        has_images = False

        # Detect images
        if page.get_images(full=True):
            has_images = True
            pix = page.get_pixmap(dpi=300)
            image_filename = f"page_{page_num + 1}.png"
            image_path = os.path.join(image_dir, image_filename)
            pix.save(image_path)

        # Skip empty pages
        if len(page_text.strip()) < 50 and not has_images:
            continue

        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            length_function=len
        )

        chunks = text_splitter.split_text(text=page_text)

        if not chunks and has_images:
            chunks = [f"Page {page_num + 1} contains visual content."]

        for chunk in chunks:
            chunks_with_metadata.append({
                "text": chunk,
                "page_number": page_num + 1,
                "has_images": has_images
            })

    doc.close()

    if not chunks_with_metadata:
        print("❌ No text extracted from PDF.")
        return []

    print(f"✅ Processed {len(chunks_with_metadata)} text chunks from {len(chunks_with_metadata)} pages.")
    return chunks_with_metadata


# -------------------------------------------------------------------
# ✨ Universal File Processor
# -------------------------------------------------------------------
def process_file(file_path: str):
    """
    Automatically detects file type and processes it (PDF, CSV, Excel, JSON, TXT).
    Returns list of text chunks with metadata.
    """
    ext = os.path.splitext(file_path)[1].lower()
    logging.info(f"📂 Processing file: {file_path} (type: {ext})")

    chunks = []

    # ---------------- PDF ----------------
    if ext == ".pdf":
        return process_pdf(file_path)

    # ---------------- CSV / Excel ----------------
    elif ext in [".csv", ".xlsx", ".xls"]:
        try:
            df = pd.read_csv(file_path) if ext == ".csv" else pd.read_excel(file_path)
            df.fillna("", inplace=True)
            text_data = df.to_string(index=False)

            # Split into chunks
            chunk_size = 1000
            for i in range(0, len(text_data), chunk_size):
                chunks.append({
                    "text": text_data[i:i + chunk_size],
                    "page_number": (i // chunk_size) + 1,
                    "has_images": False
                })

            # Optionally, add dataset summary as a final chunk
            try:
                summary = df.describe(include="all").to_string()
                chunks.append({
                    "text": f"\nDataset Summary:\n{summary}",
                    "page_number": len(chunks) + 1,
                    "has_images": False
                })
            except Exception:
                pass

            logging.info(f"✅ Extracted {len(chunks)} chunks from tabular file.")
            return chunks
        except Exception as e:
            logging.error(f"❌ Error reading Excel/CSV: {e}")
            return []

    # ---------------- JSON ----------------
    elif ext == ".json":
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            text_data = json.dumps(data, indent=2)

            for i in range(0, len(text_data), 1000):
                chunks.append({
                    "text": text_data[i:i + 1000],
                    "page_number": (i // 1000) + 1,
                    "has_images": False
                })

            logging.info(f"✅ Extracted {len(chunks)} chunks from JSON file.")
            return chunks
        except Exception as e:
            logging.error(f"❌ Error reading JSON: {e}")
            return []

    # ---------------- TXT ----------------
    elif ext == ".txt":
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                text = f.read()
            for i in range(0, len(text), 1000):
                chunks.append({
                    "text": text[i:i + 1000],
                    "page_number": (i // 1000) + 1,
                    "has_images": False
                })
            logging.info(f"✅ Extracted {len(chunks)} chunks from TXT file.")
            return chunks
        except Exception as e:
            logging.error(f"❌ Error reading TXT: {e}")
            return []

    # ---------------- Unsupported ----------------
    else:
        logging.warning(f"⚠️ Unsupported file type: {ext}")
        return []
