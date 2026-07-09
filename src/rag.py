from langchain_community.vectorstores import FAISS
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from configs.api_keys import *

with open("assets/context.txt", "r", encoding="utf-8") as f:
    projects_text = f.read()

all_texts = [projects_text]

splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=100)
docs = []
for text in all_texts:
    chunks = splitter.split_text(text)
    docs.extend([Document(page_content=c) for c in chunks])

embeddings = GoogleGenerativeAIEmbeddings(model="gemini-embedding-2-preview")

texts = [d.page_content for d in docs]
metadatas = [d.metadata for d in docs]

vectors = embeddings.embed_documents(texts)
if len(vectors) != len(texts):
    vectors = [embeddings.embed_query(t) for t in texts]

db = FAISS.from_embeddings(list(zip(texts, vectors)), embeddings, metadatas=metadatas)


def retrieve_context(query, k=1):
    results = db.similarity_search(query, k=k)
    return "\n".join([r.page_content for r in results])
