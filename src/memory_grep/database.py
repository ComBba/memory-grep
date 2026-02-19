"""Database module for memory-grep."""

import sqlite3
import hashlib
from pathlib import Path
from typing import Optional
import sqlite_vec


class MemoryDatabase:
    """SQLite database with vector search support."""
    
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.enable_load_extension(True)
        sqlite_vec.load(self.conn)
        self._init_schema()
    
    def _init_schema(self):
        """Initialize database schema."""
        cursor = self.conn.cursor()
        
        # Documents table: file metadata
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                path TEXT UNIQUE NOT NULL,
                content_hash TEXT NOT NULL,
                size_bytes INTEGER,
                modified_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                indexed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Chunks table: text chunks
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id INTEGER NOT NULL,
                content TEXT NOT NULL,
                line_start INTEGER,
                line_end INTEGER,
                chunk_index INTEGER,
                FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
            )
        """)
        
        # Vector chunks virtual table: embeddings
        cursor.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS vec_chunks USING vec0(
                embedding FLOAT[768]
            )
        """)
        
        # Index metadata
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS index_metadata (
                key TEXT PRIMARY KEY,
                value TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        self.conn.commit()
    
    def get_document_hash(self, path: str) -> Optional[str]:
        """Get content hash for a document if it exists."""
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT content_hash FROM documents WHERE path = ?",
            (path,)
        )
        row = cursor.fetchone()
        return row[0] if row else None
    
    def add_document(self, path: str, content: str) -> int:
        """Add or update a document and return its ID."""
        content_hash = hashlib.sha256(content.encode()).hexdigest()
        cursor = self.conn.cursor()
        
        # Check if document exists
        cursor.execute(
            "SELECT id FROM documents WHERE path = ?",
            (path,)
        )
        row = cursor.fetchone()
        
        if row:
            # Update existing
            cursor.execute(
                """UPDATE documents 
                   SET content_hash = ?, 
                       indexed_at = CURRENT_TIMESTAMP 
                   WHERE id = ?""",
                (content_hash, row[0])
            )
            doc_id = row[0]
            # Delete old chunks
            cursor.execute(
                "DELETE FROM chunks WHERE document_id = ?",
                (doc_id,)
            )
        else:
            # Insert new
            cursor.execute(
                """INSERT INTO documents (path, content_hash)
                    VALUES (?, ?)""",
                (path, content_hash)
            )
            doc_id = cursor.lastrowid
        
        self.conn.commit()
        return doc_id
    
    def add_chunk(self, document_id: int, content: str, 
                  line_start: int, line_end: int, chunk_index: int) -> int:
        """Add a chunk and return its ID."""
        cursor = self.conn.cursor()
        cursor.execute(
            """INSERT INTO chunks 
                (document_id, content, line_start, line_end, chunk_index)
                VALUES (?, ?, ?, ?, ?)""",
            (document_id, content, line_start, line_end, chunk_index)
        )
        chunk_id = cursor.lastrowid
        self.conn.commit()
        return chunk_id
    
    def add_embedding(self, chunk_id: int, embedding: list):
        """Add embedding for a chunk."""
        cursor = self.conn.cursor()
        cursor.execute(
            "INSERT INTO vec_chunks (rowid, embedding) VALUES (?, ?)",
            (chunk_id, embedding)
        )
        self.conn.commit()
    
    def search(self, query_embedding: list, top_k: int = 10) -> list:
        """Search for similar chunks."""
        cursor = self.conn.cursor()
        cursor.execute(
            """SELECT c.content, d.path, d.id as doc_id,
                      c.line_start, c.line_end,
                      vec_chunks.distance as score
               FROM vec_chunks
               JOIN chunks c ON vec_chunks.rowid = c.id
               JOIN documents d ON c.document_id = d.id
               WHERE vec_chunks.embedding MATCH ?
               ORDER BY score
               LIMIT ?""",
            (query_embedding, top_k)
        )
        
        results = []
        for row in cursor.fetchall():
            results.append({
                'content': row[0],
                'path': row[1],
                'doc_id': row[2],
                'line_start': row[3],
                'line_end': row[4],
                'score': row[5]
            })
        
        return results
    
    def get_stats(self) -> dict:
        """Get index statistics."""
        cursor = self.conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM documents")
        doc_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM chunks")
        chunk_count = cursor.fetchone()[0]
        
        return {
            'documents': doc_count,
            'chunks': chunk_count
        }
    
    def close(self):
        """Close database connection."""
        self.conn.close()
