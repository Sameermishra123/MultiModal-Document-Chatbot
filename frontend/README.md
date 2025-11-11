🖥️ Frontend Setup
1️⃣ Move to frontend
cd frontend

2️⃣ Install dependencies
npm install

3️⃣ Add .env.local
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000

4️⃣ Run the frontend
npm run dev


Frontend runs on: http://localhost:3000

🧩 Usage Flow

1️⃣ Open frontend at http://localhost:3000

2️⃣ Upload a file (PDF, Excel, CSV, JSON, TXT)
3️⃣ The system extracts text, generates embeddings, and stores them in Pinecone
4️⃣ Ask questions like:

“Summarize this document in 200 words”

“Explain the chart on page 3”

“Find trends from this Excel data”
5️⃣ Toggle between Show / Hide Document for PDF previews

🧠 Example Queries

“Summarize this PDF in about 500 words.”

“Explain the data trend in the Excel sheet.”

“Compare columns ‘Sales’ and ‘Revenue’.”

“What are the key research topics discussed in this paper?”

“Based on the chart, which year performed best?”

🧰 Environment Variables Summary
Variable	Description
GROQ_API_KEY	Groq API key for LLM
PINECONE_API_KEY	Pinecone vector DB API key
PINECONE_INDEX_NAME	Name of Pinecone index
NEXT_PUBLIC_API_URL	Frontend → Backend API link
🚀 Future Enhancements

Add Excel/CSV visual previews beside chat

Integrate LangChain Agents for deeper analytics

Include speech input/output

Enhance multi-document RAG support