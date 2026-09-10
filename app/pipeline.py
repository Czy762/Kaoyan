"""
Milvus-backed RAG pipeline wrapper.
- Uses MilvusDocumentStore for vector storage
- EmbeddingRetriever from sentence-transformers
- Generator: OpenAI by default (fallback: simple list)
"""
import os
from typing import List, Dict, Any
from dotenv import load_dotenv
load_dotenv()

EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
MILVUS_HOST = os.getenv("MILVUS_HOST", "milvus")
MILVUS_PORT = int(os.getenv("MILVUS_PORT", "19530"))
MILVUS_INDEX = os.getenv("MILVUS_INDEX_NAME", "recipes_index")
EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", "384"))
TOP_K = int(os.getenv("TOP_K", "10"))
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# Local import of haystack components
from haystack.document_stores import MilvusDocumentStore
from haystack.nodes import EmbeddingRetriever
from haystack import Document

# optional OpenAI
import openai
if OPENAI_API_KEY:
    openai.api_key = OPENAI_API_KEY

class RAGPipeline:
    def __init__(self):
        # connect to Milvus
        self.doc_store = MilvusDocumentStore(
            host=MILVUS_HOST,
            port=MILVUS_PORT,
            index=MILVUS_INDEX,
            embedding_dim=EMBEDDING_DIM,
            index_type="HNSW"
        )
        self.retriever = EmbeddingRetriever(document_store=self.doc_store, embedding_model=EMBEDDING_MODEL, embedding_format="dense")

    def ingest_documents(self, docs: List[Dict[str, Any]]):
        """
        docs: list of dicts with keys id, name, text, metadata
        """
        hay_docs = []
        for d in docs:
            hay_docs.append(Document(content=d.get("text", d.get("name","")), meta=d.get("metadata", {"name": d.get("name")}), id=d.get("id")))
        self.doc_store.write_documents(hay_docs)
        # create embeddings and push to milvus
        self.doc_store.update_embeddings(self.retriever)

    def retrieve(self, query: str, filters: Dict = None, top_k: int = TOP_K):
        # filters: haystack expects dict[str,List[str]] style, pass directly
        hits = self.retriever.retrieve(query, top_k=top_k, filters=filters)
        return hits

    def generate(self, prompt: str, retrieved_docs: List[Document]):
        context = "\n\n".join([f"- {d.meta.get('name','')}: {d.content[:300]}" for d in retrieved_docs])
        full_prompt = f"Context:\n{context}\n\nUser Prompt:\n{prompt}\n\nAnswer concisely with dish names from context only."
        if OPENAI_API_KEY:
            try:
                resp = openai.ChatCompletion.create(
                    model="gpt-3.5-turbo",
                    messages=[{"role":"system","content":"You are a helpful assistant that MUST only recommend dishes that appear in the provided context."},
                              {"role":"user","content":full_prompt}],
                    max_tokens=400,
                    temperature=0.0
                )
                return resp["choices"][0]["message"]["content"].strip()
            except Exception as e:
                return f"(generator error) {str(e)}"
        else:
            names = [d.meta.get("name","(unknown)") for d in retrieved_docs[:5]]
            return "Fallback recommendation (no OpenAI key):\n" + "\n".join(names)
