🧠 MultiModal Document Chatbot
📘 Overview

The MultiModal Document Chatbot is an advanced AI-powered system that allows users to upload and analyze multiple types of documents (PDF, CSV, Excel, JSON, TXT).
It combines text retrieval, visual understanding, and LLM reasoning to provide meaningful answers, summaries, and insights from uploaded content.

Built using FastAPI + Next.js + Pinecone + Groq + LangChain, it performs Retrieval-Augmented Generation (RAG) with document embeddings and image reasoning.

⚙️ Key Features

✅ Supports multiple file formats — PDF, CSV, Excel, JSON, and TXT
✅ Multimodal RAG pipeline — extracts text and image data from documents
✅ Vector search with Pinecone — fast, scalable retrieval
✅ LLM-powered understanding — answers complex queries and summarizes content
✅ Visual query support — charts and graphs analyzed using VLM
✅ Interactive UI — real-time streaming chat interface built in Next.js
✅ Web search integration — fetches external context when enabled
✅ PDF Viewer Toggle — view or hide document beside the chat pane

🏗️ Tech Stack
🧩 Backend

Python (FastAPI)

Pinecone for vector embeddings

Sentence-Transformers (all-mpnet-base-v2) for text embeddings

Groq API (LLaMA 3.3 70B) for LLM responses

SQLAlchemy + Alembic for database persistence

LangChain (optional) for structured RAG pipelines

💻 Frontend

Next.js (React + Tailwind CSS)

SSE-based streaming chat

Dynamic PDF/CSV/JSON upload

Real-time visualization toggle

📁 Project Structure
MultiModal-Document-Chatbot/
│
├── backend/
│   ├── main.py                # FastAPI entry point
│   ├── document_processor.py  # Handles multi-file text extraction
│   ├── vector_store.py        # Embedding + Pinecone operations
│   ├── llm_handler.py         # LLM (Groq) logic + chat streaming
│   ├── vlm_handler.py         # Visual query handling (charts/images)
│   ├── web_search.py          # Optional web search layer
│   ├── database.py            # SQLAlchemy + Alembic setup
│   └── uploads/               # Uploaded files (PDF/CSV/Excel/etc.)
│
├── frontend/
│   ├── src/app/
│   │   ├── page.js            # Main chat UI logic
│   │   ├── layout.js          # Layout setup
│   │   └── globals.css        # Tailwind CSS
│   ├── public/
│   └── package.json
│
├── .env                       # Environment variables
├── README.md                  # Main documentation (this file)
└── requirements.txt           # Python dependencies

⚡ Backend Setup
1️⃣ Create a virtual environment
cd backend
python -m venv .venv
source .venv/Scripts/activate   # (Windows)
# or
source .venv/bin/activate       # (macOS/Linux)

2️⃣ Install dependencies
pip install -r requirements.txt

3️⃣ Create .env file in backend/
GROQ_API_KEY=your_groq_api_key
PINECONE_API_KEY=your_pinecone_api_key
PINECONE_INDEX_NAME=multimodal-document

4️⃣ Initialize and upgrade database
alembic upgrade head

5️⃣ Run FastAPI backend
uvicorn main:app --reload


Backend runs on: http://127.0.0.1:8000