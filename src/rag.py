import os
from dotenv import load_dotenv
from langchain_community.vectorstores import FAISS
# Change: Import Google instead of OpenAI
from langchain_google_genai import GoogleGenerativeAIEmbeddings 
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
# from PyPDF2 import PdfReader

# Load your API Key
load_dotenv()
# Ensure you have GOOGLE_API_KEY in your .env file
os.environ["GOOGLE_API_KEY"] = "AIzaSyD055PyOjKcBQxLaKFLUTvLeOB0qNEph1g"
# 1. Load PDF CV
# pdf_path = "assets/NaseerCV.pdf"
# pdf = PdfReader(pdf_path)
# pdf_text = ""
# for page in pdf.pages:
#     pdf_text += page.extract_text() + "\n"

# 2. Load text file of projects
with open("assets/completed_projects.txt", "r", encoding="utf-8") as f:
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




