"""Indexer module for memory-grep."""

from pathlib import Path
from typing import List, Iterator, Tuple
import hashlib
from tqdm import tqdm

from .database import MemoryDatabase
from .embedder import Embedder


class Indexer:
    """File indexer with chunking and embedding."""
    
    CHUNK_SIZE = 500  # tokens
    CHUNK_OVERLAP = 50  # tokens
    
    def __init__(self, db: MemoryDatabase, embedder: Embedder):
        self.db = db
        self.embedder = embedder
    
    def index_files(self, paths: List[Path], patterns: List[str] = None, 
                    exclude: List[str] = None, progress: bool = True) -> dict:
        """Index files and return statistics."""
        if patterns is None:
            patterns = ['*.txt', '*.md', '*.py', '*.js', '*.ts', '*.rs', '*.go']
        if exclude is None:
            exclude = ['node_modules', '.git', '__pycache__', '.venv', 'venv']
        
        files = self._collect_files(paths, patterns, exclude)
        
        stats = {'indexed': 0, 'skipped': 0, 'chunks': 0, 'errors': 0}
        
        iterator = tqdm(files, desc="Indexing") if progress else files
        
        for file_path in iterator:
            try:
                result = self._index_file(file_path)
                if result:
                    stats['indexed'] += 1
                    stats['chunks'] += result['chunks']
                else:
                    stats['skipped'] += 1
            except Exception as e:
                if progress:
                    tqdm.write(f"❌ Error indexing {file_path}: {e}")
                stats['errors'] += 1
        
        return stats
    
    def _collect_files(self, paths: List[Path], patterns: List[str], 
                       exclude: List[str]) -> List[Path]:
        """Collect files matching patterns."""
        files = []
        for path in paths:
            if path.is_file():
                files.append(path)
            elif path.is_dir():
                for pattern in patterns:
                    for file_path in path.rglob(pattern):
                        # Check exclude
                        if any(ex in str(file_path) for ex in exclude):
                            continue
                        files.append(file_path)
        return files
    
    def _index_file(self, file_path: Path) -> dict:
        """Index a single file. Returns None if already indexed."""
        # Read file
        try:
            content = file_path.read_text(encoding='utf-8')
        except UnicodeDecodeError:
            # Try with different encoding
            content = file_path.read_text(encoding='latin-1')
        
        # Check hash
        content_hash = hashlib.sha256(content.encode()).hexdigest()
        existing_hash = self.db.get_document_hash(str(file_path))
        
        if existing_hash == content_hash:
            # File unchanged
            return None
        
        # Add document
        doc_id = self.db.add_document(str(file_path), content)
        
        # Chunk content
        chunks = list(self._chunk_text(content))
        
        # Embed and store chunks
        for idx, (chunk_text, line_start, line_end) in enumerate(chunks):
            chunk_id = self.db.add_chunk(
                doc_id, chunk_text, line_start, line_end, idx
            )
            
            # Embed
            embedding = self.embedder.embed([chunk_text])[0]
            self.db.add_embedding(chunk_id, embedding)
        
        return {'chunks': len(chunks)}
    
    def _chunk_text(self, text: str) -> Iterator[Tuple[str, int, int]]:
        """Split text into overlapping chunks with line numbers."""
        lines = text.split('\n')
        chunk_lines = []
        chunk_start = 0
        line_count = 0
        
        for i, line in enumerate(lines):
            chunk_lines.append(line)
            line_count += len(line.split())  # Rough token count
            
            if line_count >= self.CHUNK_SIZE:
                # Yield chunk
                chunk_text = '\n'.join(chunk_lines)
                yield (chunk_text, chunk_start + 1, i + 1)
                
                # Keep overlap for next chunk
                overlap_lines = chunk_lines[-self.CHUNK_OVERLAP:]
                chunk_lines = overlap_lines if overlap_lines else []
                chunk_start = i - len(overlap_lines) + 1
                line_count = sum(len(l.split()) for l in chunk_lines)
        
        # Yield remaining
        if chunk_lines:
            chunk_text = '\n'.join(chunk_lines)
            yield (chunk_text, chunk_start + 1, len(lines))
