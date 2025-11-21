import chromadb
from chromadb.config import Settings
from typing import List, Dict
import os
from pathlib import Path


class VectorStore:
    def __init__(self, persist_directory: str = "./data/vectordb"):
        self.persist_directory = Path(persist_directory)
        self.persist_directory.mkdir(parents=True, exist_ok=True)

        self.client = chromadb.PersistentClient(
            path=str(self.persist_directory),
            settings=Settings(
                anonymized_telemetry=False,
                allow_reset=True
            )
        )

        # Get or create collection
        self.collection = self.client.get_or_create_collection(
            name="clinic_faqs",
            metadata={"hnsw:space": "cosine"}
        )

    def add_documents(
            self,
            documents: List[str],
            metadatas: List[Dict],
            ids: List[str]
    ):
        self.collection.add(
            documents=documents,
            metadatas=metadatas,
            ids=ids
        )

    def query(
            self,
            query_text: str,
            n_results: int = 3
    ) -> Dict:
        results = self.collection.query(
            query_texts=[query_text],
            n_results=n_results
        )
        return results

    def reset(self):
        self.client.delete_collection("clinic_faqs")
        self.collection = self.client.get_or_create_collection(
            name="clinic_faqs",
            metadata={"hnsw:space": "cosine"}
        )

    def count(self) -> int:
        return self.collection.count()
