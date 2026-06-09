from __future__ import annotations

from pathlib import Path
from typing import Any

import chromadb

from rag.parser import parse_policy_markdown


class ChromaPolicyStore:
    """Student scaffold for the real Chroma-backed policy index."""

    def __init__(
        self,
        persist_directory: Path,
        embedding_model: Any,
        collection_name: str = "policy_chunks",
    ) -> None:
        # TODO 1:
        # - tạo PersistentClient
        # - get_or_create_collection
        # - lưu embedding_model để dùng cho add/query
        self.persist_directory = persist_directory
        self.embedding_model = embedding_model
        self.collection_name = collection_name

        persist_directory.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(persist_directory))
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def ensure_index(self, markdown_path: Path) -> None:
        # TODO 2:
        # - nếu collection rỗng thì rebuild từ markdown
        if self.collection.count() == 0:
            self.rebuild(markdown_path)

    def rebuild(self, markdown_path: Path) -> None:
        # TODO 3:
        # - parse markdown thành chunks
        # - embed documents bằng all-MiniLM-L6-v2
        # - add ids/documents/metadatas/embeddings vào collection
        markdown_text = markdown_path.read_text(encoding="utf-8")
        chunks = parse_policy_markdown(markdown_text)

        if self.collection.count() > 0:
            self.collection.delete(where={})

        if not chunks:
            return

        ids = [f"chunk_{i}" for i in range(len(chunks))]
        documents = [chunk["rendered_text"] for chunk in chunks]
        metadatas = [
            {
                "section_h2": chunk["section_h2"],
                "section_h3": chunk["section_h3"],
                "citation": chunk["citation"],
            }
            for chunk in chunks
        ]

        embeddings = self.embedding_model.embed_documents(documents)

        self.collection.add(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
            embeddings=embeddings,
        )

    def search(self, query: str, top_k: int = 4) -> list[dict[str, Any]]:
        # TODO 4:
        # - embed query
        # - query Chroma
        # - trả list hits có citation, content, distance
        query_embedding = self.embedding_model.embed_query(query)

        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
        )

        hits = []
        if results and results["ids"] and len(results["ids"]) > 0:
            for i, doc_id in enumerate(results["ids"][0]):
                hit = {
                    "id": doc_id,
                    "content": results["documents"][0][i],
                    "citation": results["metadatas"][0][i]["citation"],
                    "distance": results["distances"][0][i] if "distances" in results else None,
                }
                hits.append(hit)

        return hits
