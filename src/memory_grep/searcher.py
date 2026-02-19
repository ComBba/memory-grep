"""Search module for memory-grep."""

from typing import List, Dict
from .database import MemoryDatabase
from .embedder import Embedder


class Searcher:
    """Semantic search over indexed files."""
    
    def __init__(self, db: MemoryDatabase, embedder: Embedder):
        self.db = db
        self.embedder = embedder
    
    def search(self, query: str, limit: int = 10, 
               threshold: float = None) -> List[Dict]:
        """Search for query and return results."""
        # Embed query
        query_embedding = self.embedder.embed_query(query)
        
        # Search
        results = self.db.search(query_embedding, top_k=limit)
        
        # Filter by threshold if provided
        if threshold is not None:
            results = [r for r in results if r['score'] <= threshold]
        
        return results
    
    def format_result(self, result: Dict, show_score: bool = True) -> str:
        """Format a search result for display."""
        lines = []
        
        # Header with path and score
        if show_score:
            lines.append(f"📄 {result['path']} (score: {result['score']:.3f})")
        else:
            lines.append(f"📄 {result['path']}")
        
        # Content snippet
        content = result['content'].strip()
        # Truncate if too long
        if len(content) > 200:
            content = content[:197] + "..."
        
        lines.append(f"   {content}")
        lines.append(f"   Lines {result['line_start']}-{result['line_end']}")
        
        return '\n'.join(lines)
