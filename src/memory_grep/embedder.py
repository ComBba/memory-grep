"""Embedding module for memory-grep."""

from sentence_transformers import SentenceTransformer
from typing import List
import numpy as np


class Embedder:
    """Sentence transformer embedder."""
    
    MODEL_NAME = "nomic-ai/nomic-embed-text-v1.5"
    
    def __init__(self):
        self.model = None
        self._load_model()
    
    def _load_model(self):
        """Load the embedding model."""
        if self.model is None:
            self.model = SentenceTransformer(self.MODEL_NAME)
    
    def embed(self, texts: List[str]) -> List[List[float]]:
        """Embed texts and return vectors."""
        if isinstance(texts, str):
            texts = [texts]
        
        # Nomic requires "search_document:" prefix for documents
        prefixed = [f"search_document: {t}" for t in texts]
        embeddings = self.model.encode(prefixed, convert_to_numpy=True)
        return embeddings.tolist()
    
    def embed_query(self, query: str) -> List[float]:
        """Embed a search query."""
        # Nomic requires "search_query:" prefix for queries
        prefixed = f"search_query: {query}"
        embedding = self.model.encode([prefixed], convert_to_numpy=True)
        return embedding[0].tolist()
    
    @property
    def dimension(self) -> int:
        """Get embedding dimension."""
        return 768
