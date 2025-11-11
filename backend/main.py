import os
import shutil
import json
import asyncio
from fastapi import FastAPI, UploadFile, File, Depends
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session
import logging

# 🧩 Updated import
from document_processor import process_file   # ✅ instead of process_pdf

from vector_store import embed_chunks_and_upload_to_pinecone, query_pinecone
from llm_handler import get_chat_response, is_casual_conversation
from vlm_handler import query_image_with_vlm, is_visual_query, analyze_chart_comprehensively
from web_search import search_web
import database

# ---------------------------------------------------------------------
# ⚙️ Setup
# ---------------------------------------------------------------------
UPLOAD_DIRECTORY = "./uploads"
os.makedirs(UPLOAD_DIRECTORY, exist_ok=True)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - [VERITAS] - %(message)s")

app = FastAPI(title="Veritas Backend", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory state
app.state.current_doc_filename = None
app.state.chat_history = []

# ---------------------------------------------------------------------
# 🧾 Models
# ---------------------------------------------------------------------
class ChatRequest(BaseModel):
    message: str
    search_web: bool = True

# ---------------------------------------------------------------------
# 📤 Upload Endpoint
# ---------------------------------------------------------------------
@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...), db: Session = Depends(database.get_db)):
    file_path = os.path.join(UPLOAD_DIRECTORY, file.filename)
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Save metadata
    db_document = database.Document(filename=file.filename)
    db.add(db_document)
    db.commit()

    app.state.current_doc_filename = file.filename
    app.state.chat_history = []

    logging.info(f"📄 Processing new upload: {file.filename}")
    chunks = process_file(file_path)  # ✅ handles PDF, CSV, Excel, JSON, TXT

    if not chunks:
        return {"message": "❌ Could not extract text from the file."}

    embed_chunks_and_upload_to_pinecone(chunks, file_id=file.filename)
    logging.info(f"✅ {file.filename}: Uploaded {len(chunks)} chunks to Pinecone")

    return {"message": f"✅ Successfully processed '{file.filename}' with {len(chunks)} chunks."}

# ---------------------------------------------------------------------
# 🖼️ Helper: Image Path Resolver
# ---------------------------------------------------------------------
def get_image_path_from_page(page_number, filename):
    image_dir = os.path.join(UPLOAD_DIRECTORY, os.path.splitext(filename)[0], "images")
    image_path = os.path.join(image_dir, f"page_{int(page_number)}.png")

    if os.path.exists(image_path):
        return image_path
    logging.warning(f"[WARN] Missing image for page {page_number}: {image_path}")
    return None

# ---------------------------------------------------------------------
# 💬 Chat Endpoint
# ---------------------------------------------------------------------
@app.post("/api/chat")
async def chat(request: ChatRequest):
    logging.info(f"\n=== NEW QUERY: {request.message} ===")
    app.state.chat_history.append({"role": "user", "content": request.message})

    # Handle casual chat
    is_casual, casual_resp = is_casual_conversation(request.message)
    if is_casual:
        async def casual_stream():
            metadata = {"type": "metadata", "citations": [], "used_vlm": False, "vlm_pages": [], "response_type": "casual"}
            yield f"data: {json.dumps(metadata)}\n\n"
            yield f"data: {json.dumps({'type': 'content', 'content': casual_resp})}\n\n"
            yield "data: [DONE]\n\n"
        return StreamingResponse(casual_stream(), media_type="text/event-stream")

    # Require file upload
    if not app.state.current_doc_filename:
        async def no_doc_stream():
            msg = "Please upload a file first."
            metadata = {"type": "metadata", "citations": [], "used_vlm": False, "vlm_pages": [], "response_type": "no_document"}
            yield f"data: {json.dumps(metadata)}\n\n"
            yield f"data: {json.dumps({'type': 'content', 'content': msg})}\n\n"
            yield "data: [DONE]\n\n"
        return StreamingResponse(no_doc_stream(), media_type="text/event-stream")

    # -----------------------------------------------------------------
    # 🧠 RAG + VLM + Web Fusion
    # -----------------------------------------------------------------
    try:
        text_context, matches, pages_with_images = query_pinecone(request.message)
    except Exception as e:
        logging.error(f"Pinecone query error: {e}")
        matches, text_context, pages_with_images = [], "", {}

    if not matches or matches[0].get("score", 0) < 0.2:
        async def general_stream():
            metadata = {"type": "metadata", "citations": [], "used_vlm": False, "vlm_pages": [], "response_type": "general"}
            yield f"data: {json.dumps(metadata)}\n\n"
            full_response = ""
            async for chunk in get_chat_response(request.message, "No relevant document context found.", app.state.chat_history, stream=True):
                full_response += chunk
                yield f"data: {json.dumps({'type': 'content', 'content': chunk})}\n\n"
            app.state.chat_history.append({"role": "bot", "content": full_response})
            yield "data: [DONE]\n\n"
        return StreamingResponse(general_stream(), media_type="text/event-stream")

    citation_pages = sorted({m['metadata'].get('page_number') for m in matches if m['metadata'].get('page_number')})[:5]

    async def response_stream():
        vlm_context, vlm_pages_used = "", []
        if is_visual_query(request.message) and pages_with_images:
            logging.info("[VLM] Visual query detected.")
            sorted_pages = sorted(pages_with_images.items(), key=lambda x: x[1], reverse=True)[:3]
            for page_num, _ in sorted_pages:
                img_path = get_image_path_from_page(page_num, app.state.current_doc_filename)
                if not img_path:
                    continue
                if any(k in request.message.lower() for k in ['chart', 'graph', 'value', 'score', 'trend']):
                    answer = analyze_chart_comprehensively(img_path, request.message)
                else:
                    answer = query_image_with_vlm(img_path, request.message)
                if answer and len(answer) > 10:
                    vlm_context += f"\n\n[Visual content from page {page_num}]: {answer}"
                    vlm_pages_used.append(page_num)

        rag_context = f"""
You are Veritas, an advanced AI assistant helping users analyze uploaded data and documents.

Below is the extracted content from the user's file.
Use ONLY this content to summarize or answer accurately and truthfully.

--- CONTEXT START ---
{text_context.strip() if text_context else "No text found."}
--- CONTEXT END ---
"""
        if vlm_context:
            rag_context += f"\n--- VISUAL CONTEXT ---\n{vlm_context.strip()}\n"

        metadata = {
            "type": "metadata",
            "citations": citation_pages,
            "used_vlm": bool(vlm_pages_used),
            "vlm_pages": vlm_pages_used,
            "response_type": "document_query",
        }
        yield f"data: {json.dumps(metadata)}\n\n"

        full_response = ""
        if request.search_web:
            logging.info("[Web] Search enabled.")
            web_results = await asyncio.to_thread(search_web, request.message)
            if web_results:
                combined = rag_context + f"\n\n🌐 Web Search Results:\n{web_results}"
                async for chunk in get_chat_response(request.message, combined, app.state.chat_history, stream=True):
                    full_response += chunk
                    yield f"data: {json.dumps({'type': 'content', 'content': chunk})}\n\n"
            else:
                async for chunk in get_chat_response(request.message, rag_context, app.state.chat_history, stream=True):
                    full_response += chunk
                    yield f"data: {json.dumps({'type': 'content', 'content': chunk})}\n\n"
        else:
            async for chunk in get_chat_response(request.message, rag_context, app.state.chat_history, stream=True):
                full_response += chunk
                yield f"data: {json.dumps({'type': 'content', 'content': chunk})}\n\n"

        app.state.chat_history.append({"role": "bot", "content": full_response})
        yield "data: [DONE]\n\n"

    return StreamingResponse(response_stream(), media_type="text/event-stream")

# ---------------------------------------------------------------------
# 🔍 Root
# ---------------------------------------------------------------------
@app.get("/")
def root():
    return {"message": "Hello from Veritas Backend!"}
