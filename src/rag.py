from langchain_community.vectorstores import FAISS
# Change: Import Google instead of OpenAI
from langchain_google_genai import GoogleGenerativeAIEmbeddings 
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
# from PyPDF2 import PdfReader

from configs.api_keys import *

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



texts = [d.page_content for d in docs]
metadatas = [d.metadata for d in docs]

# Some embedding backends occasionally return a single vector for a whole batch.
# FAISS requires exactly one embedding per text, so we enforce that here.
vectors = embeddings.embed_documents(texts)
if len(vectors) != len(texts):
    vectors = [embeddings.embed_query(t) for t in texts]

db = FAISS.from_embeddings(list(zip(texts, vectors)), embeddings, metadatas=metadatas)
# 6. Function to retrieve context
def retrieve_context(query, k=1):
    results = db.similarity_search(query, k=k)
    return "\n".join([r.page_content for r in results])




