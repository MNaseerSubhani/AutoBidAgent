import os
from dotenv import load_dotenv
from langchain_community.vectorstores import FAISS
# Change: Import Google instead of OpenAI
from langchain_google_genai import GoogleGenerativeAIEmbeddings 
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
# from PyPDF2 import PdfReader

# Load environment variables from `.env` (if present).
load_dotenv()

# `langchain_google_genai` reads `GOOGLE_API_KEY` from env.
# Public users should set `GEMINI_KEY` in `.env` (see README); we map it here.
google_api_key = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_KEY")
if not google_api_key or "PASTE_" in str(google_api_key):
    raise RuntimeError(
        "Missing Google API key. Set `GEMINI_KEY` (recommended) or `GOOGLE_API_KEY` in your .env."
    )
os.environ["GOOGLE_API_KEY"] = google_api_key

# 2. Load text file of projects
with open("assets/context.txt", "r", encoding="utf-8") as f:
    projects_text = f.read()

# 3. Combine all text sources
all_texts = [ projects_text]

# 4. Split large texts into chunks
splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=100)
docs = []
for text in all_texts:
    chunks = splitter.split_text(text)
    docs.extend([Document(page_content=c) for c in chunks])

# 5. Create FAISS vector store using Gemini
# 'models/embedding-001' is the standard free-tier embedding model
embeddings = GoogleGenerativeAIEmbeddings(model="gemini-embedding-2-preview")

db = FAISS.from_documents(
    docs,
    embeddings
)
# 6. Function to retrieve context
def retrieve_context(query, k=1):
    results = db.similarity_search(query, k=k)
    return "\n".join([r.page_content for r in results])




