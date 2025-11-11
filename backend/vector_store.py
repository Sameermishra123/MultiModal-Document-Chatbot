# backend/vector_store.py
import os
import logging
from dotenv import load_dotenv
from pinecone import Pinecone, ServerlessSpec
from sentence_transformers import SentenceTransformer

# ---------------------------------------------------------------------
# ⚙️ Initialization
# ---------------------------------------------------------------------
load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s - [VECTOR] - %(message)s")

PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
INDEX_NAME = os.getenv("PINECONE_INDEX_NAME", "multimodal-document")

if not PINECONE_API_KEY:
    raise ValueError("❌ Missing PINECONE_API_KEY in .env file!")

pc = Pinecone(api_key=PINECONE_API_KEY)

# ---------------------------------------------------------------------
# 🧠 Load Embedding Model
# ---------------------------------------------------------------------
logging.info("Loading embedding model (all-mpnet-base-v2)...")
model = SentenceTransformer("sentence-transformers/all-mpnet-base-v2")
embedding_dim = model.get_sentence_embedding_dimension()
logging.info(f"✅ Embedding model loaded successfully. Dimension: {embedding_dim}")

# ---------------------------------------------------------------------
# 🧱 Ensure Pinecone Index Exists (with Dimension Validation)
# ---------------------------------------------------------------------
existing_indexes = pc.list_indexes().names()

if INDEX_NAME in existing_indexes:
    # Fetch index stats to verify dimension
    index_desc = pc.describe_index(INDEX_NAME)
    current_dim = index_desc.dimension

    if current_dim != embedding_dim:
        logging.warning(
            f"⚠️ Dimension mismatch detected! Index={current_dim}, Model={embedding_dim}. "
            f"Recreating Pinecone index '{INDEX_NAME}'..."
        )
        pc.delete_index(INDEX_NAME)
        pc.create_index(
            name=INDEX_NAME,
            dimension=embedding_dim,
            metric="cosine",
            spec=ServerlessSpec(cloud="aws", region="us-east-1"),
        )
        logging.info(f"✅ Index '{INDEX_NAME}' recreated with correct dimension {embedding_dim}.")
    else:
        logging.info(f"🔗 Using existing Pinecone index: {INDEX_NAME} (dim={current_dim})")
else:
    logging.info(f"🪶 Creating new Pinecone index '{INDEX_NAME}' (dim={embedding_dim})...")
    pc.create_index(
        name=INDEX_NAME,
        dimension=embedding_dim,
        metric="cosine",
        spec=ServerlessSpec(cloud="aws", region="us-east-1"),
    )
    logging.info(f"✅ Pinecone index '{INDEX_NAME}' created successfully.")

index = pc.Index(INDEX_NAME)

# ---------------------------------------------------------------------
# 🧩 Embed & Upload Chunks
# ---------------------------------------------------------------------
def embed_chunks_and_upload_to_pinecone(chunks_with_metadata: list, file_id: str, batch_size: int = 100):
    """
    Converts document chunks to embeddings and uploads them to Pinecone with metadata.
    """
    if not chunks_with_metadata:
        logging.warning("⚠️ No chunks provided for embedding.")
        return

    logging.info(f"🧠 Embedding {len(chunks_with_metadata)} chunks for file_id: {file_id}")

    try:
        chunks = [item["text"] for item in chunks_with_metadata]
        embeddings = model.encode(chunks, batch_size=16, show_progress_bar=True).tolist()

        vectors_to_upsert = [
            {
                "id": f"{file_id}-chunk-{i}",
                "values": emb,
                "metadata": {
                    "text": chunk,
                    "page_number": chunks_with_metadata[i]["page_number"],
                    "has_images": chunks_with_metadata[i].get("has_images", False),
                    "file_id": file_id,
                },
            }
            for i, (chunk, emb) in enumerate(zip(chunks, embeddings))
        ]

        # Batch upload for reliability
        for i in range(0, len(vectors_to_upsert), batch_size):
            batch = vectors_to_upsert[i:i + batch_size]
            index.upsert(vectors=batch)
            logging.info(f"📤 Upserted batch {i // batch_size + 1} ({len(batch)} vectors)")

        logging.info(f"✅ Successfully upserted {len(vectors_to_upsert)} vectors to Pinecone.")

    except Exception as e:
        logging.error(f"❌ Error during embedding or upserting: {e}")
        raise


# ---------------------------------------------------------------------
# 🔍 Query Pinecone
# ---------------------------------------------------------------------
def query_pinecone(query: str, top_k: int = 5, score_threshold: float = 0.2):
    """
    Embeds query and retrieves the top_k most relevant chunks.
    Returns: (context_text, matches, pages_with_images)
    """
    try:
        logging.info(f"🔎 Querying Pinecone with top_k={top_k}, threshold={score_threshold}")
        query_embedding = model.encode(query).tolist()

        results = index.query(
            vector=query_embedding,
            top_k=top_k,
            include_metadata=True,
        )

        matches = [
            m for m in results.get("matches", [])
            if m.get("score", 0) >= score_threshold
        ]

        if not matches:
            logging.warning("⚠️ No relevant matches found. Try lowering the score threshold or re-uploading.")
            return "", [], {}

        context = " ".join([m["metadata"]["text"] for m in matches])

        pages_with_images = {}
        for m in matches:
            if m["metadata"].get("has_images", False):
                p = m["metadata"]["page_number"]
                s = m["score"]
                if p not in pages_with_images or s > pages_with_images[p]:
                    pages_with_images[p] = s

        logging.info(f"✅ Retrieved {len(matches)} matches with context length {len(context)}")
        return context, matches, pages_with_images

    except Exception as e:
        logging.error(f"❌ Error querying Pinecone: {e}")
        return "", [], {}
