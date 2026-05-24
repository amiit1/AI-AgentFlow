from __future__ import annotations

import os
from functools import lru_cache

from langchain_community.document_loaders import TextLoader
from langchain_community.vectorstores import Chroma
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from config.settings import get_settings


@lru_cache()
def get_vector_store() -> Chroma:
    """Initialize or load the local Chroma vector store."""
    settings = get_settings()
    embeddings = GoogleGenerativeAIEmbeddings(
        model="models/text-embedding-004",
        google_api_key=settings.google_api_key,
    )
    
    persist_dir = os.path.join(os.path.dirname(__file__), "..", "data", "chroma_db")
    data_file = os.path.join(os.path.dirname(__file__), "..", "data", "clinic_guidelines.md")

    # If the DB doesn't exist, build it from the markdown file
    if not os.path.exists(persist_dir):
        if not os.path.exists(data_file):
            # Create a dummy store if the file is missing to prevent crashes
            return Chroma.from_texts(["No guidelines available."], embeddings)

        loader = TextLoader(data_file)
        docs = loader.load()
        text_splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
        splits = text_splitter.split_documents(docs)
        
        vectorstore = Chroma.from_documents(
            documents=splits, 
            embedding=embeddings,
            persist_directory=persist_dir
        )
        return vectorstore

    # Otherwise, load the existing DB
    return Chroma(persist_directory=persist_dir, embedding_function=embeddings)


def search_guidelines(query: str, k: int = 2) -> str:
    """Search the vector store for guidelines relevant to the query."""
    if not query:
        return ""
        
    try:
        vectorstore = get_vector_store()
        docs = vectorstore.similarity_search(query, k=k)
        
        if not docs:
            return ""
            
        return "\n\n".join(doc.page_content for doc in docs)
    except Exception as exc:
        print(f"RAG Search Error: {exc}")
        return ""
