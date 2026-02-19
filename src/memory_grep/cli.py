"""CLI module for memory-grep."""

import typer
from pathlib import Path
from typing import Optional, List
import sys
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.panel import Panel
from rich.text import Text

from .database import MemoryDatabase
from .embedder import Embedder
from .indexer import Indexer
from .searcher import Searcher


app = typer.Typer(
    name="memory-grep",
    help="Local semantic search for your files",
    no_args_is_help=True
)
console = Console()

# Default data directory
DEFAULT_DATA_DIR = Path.home() / ".memory-grep"


def get_db_path(data_dir: Path) -> Path:
    """Get database path."""
    return data_dir / "index.db"


@app.command()
def init(
    data_dir: Optional[Path] = typer.Option(
        DEFAULT_DATA_DIR,
        "--data-dir", "-d",
        help="Directory for index storage"
    ),
    force: bool = typer.Option(
        False,
        "--force", "-f",
        help="Force reinitialize even if exists"
    )
):
    """Initialize memory-grep index."""
    data_dir = Path(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    
    db_path = get_db_path(data_dir)
    
    if db_path.exists() and not force:
        console.print(f"⚠️  Index already exists at {db_path}")
        console.print("   Use --force to reinitialize")
        raise typer.Exit(1)
    
    # Create database
    try:
        db = MemoryDatabase(db_path)
        db.close()
        console.print(f"✅ Index initialized at {data_dir}")
    except Exception as e:
        console.print(f"❌ Failed to initialize: {e}")
        raise typer.Exit(1)


@app.command()
def index(
    paths: List[Path] = typer.Argument(..., help="Files or directories to index"),
    recursive: bool = typer.Option(
        True,
        "--recursive/--no-recursive",
        help="Recursively index directories"
    ),
    pattern: Optional[str] = typer.Option(
        None,
        "--pattern", "-p",
        help="File pattern to match (e.g., '*.md')"
    ),
    exclude: Optional[str] = typer.Option(
        None,
        "--exclude", "-e",
        help="Patterns to exclude (comma-separated)"
    ),
    data_dir: Optional[Path] = typer.Option(
        DEFAULT_DATA_DIR,
        "--data-dir", "-d",
        help="Index directory"
    )
):
    """Index files for semantic search."""
    db_path = get_db_path(data_dir)
    
    if not db_path.exists():
        console.print("❌ Index not found. Run 'memory-grep init' first.")
        raise typer.Exit(1)
    
    # Parse patterns
    patterns = ['*.txt', '*.md', '*.py', '*.js', '*.ts', '*.rs', '*.go']
    if pattern:
        patterns = [pattern]
    
    exclude_patterns = ['node_modules', '.git', '__pycache__', '.venv', 'venv']
    if exclude:
        exclude_patterns.extend(exclude.split(','))
    
    console.print("🔧 Loading embedding model...")
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        progress.add_task("Loading model...", total=None)
        
        try:
            db = MemoryDatabase(db_path)
            embedder = Embedder()
            indexer = Indexer(db, embedder)
        except Exception as e:
            console.print(f"❌ Failed to load: {e}")
            raise typer.Exit(1)
    
    console.print(f"📁 Indexing {len(paths)} path(s)...")
    console.print()
    
    # Index
    try:
        stats = indexer.index_files(
            paths=[Path(p) for p in paths],
            patterns=patterns,
            exclude=exclude_patterns,
            progress=True
        )
        
        console.print()
        console.print("✅ Indexing complete!")
        console.print(f"   Files indexed: {stats['indexed']}")
        console.print(f"   Chunks created: {stats['chunks']}")
        console.print(f"   Skipped (unchanged): {stats['skipped']}")
        if stats['errors'] > 0:
            console.print(f"   Errors: {stats['errors']}")
        
    except Exception as e:
        console.print(f"❌ Indexing failed: {e}")
        raise typer.Exit(1)
    
    db.close()


@app.command()
def search(
    query: str = typer.Argument(..., help="Search query"),
    limit: int = typer.Option(
        10,
        "--limit", "-n",
        help="Maximum number of results"
    ),
    data_dir: Optional[Path] = typer.Option(
        DEFAULT_DATA_DIR,
        "--data-dir", "-d",
        help="Index directory"
    ),
    threshold: Optional[float] = typer.Option(
        None,
        "--threshold", "-t",
        help="Similarity threshold (lower is better)"
    ),
    json_output: bool = typer.Option(
        False,
        "--json", "-j",
        help="Output as JSON"
    )
):
    """Search indexed files."""
    db_path = get_db_path(data_dir)
    
    if not db_path.exists():
        console.print("❌ Index not found. Run 'memory-grep init' first.")
        raise typer.Exit(1)
    
    try:
        db = MemoryDatabase(db_path)
        embedder = Embedder()
        searcher = Searcher(db, embedder)
        
        # Show stats
        stats = db.get_stats()
        console.print(f"🔍 Searching {stats['documents']} documents, {stats['chunks']} chunks...")
        console.print()
        
        # Search
        results = searcher.search(query, limit=limit, threshold=threshold)
        
        if not results:
            console.print("❌ No results found")
            return
        
        # Display results
        if json_output:
            import json
            console.print(json.dumps(results, indent=2, ensure_ascii=False))
        else:
            console.print(f"📝 Results ({len(results)} found):\n")
            
            for i, result in enumerate(results, 1):
                # Format result
                title = Text(f"{i}. ", style="bold cyan")
                path = Text(result['path'], style="green")
                score = Text(f" (score: {result['score']:.3f})", style="dim")
                
                console.print(title + path + score)
                
                # Content snippet
                content = result['content'].strip()
                if len(content) > 150:
                    content = content[:147] + "..."
                console.print(f"   {content}", style="dim")
                console.print()
        
        db.close()
        
    except Exception as e:
        console.print(f"❌ Search failed: {e}")
        import traceback
        console.print(traceback.format_exc())
        raise typer.Exit(1)


@app.command()
def stats(
    data_dir: Optional[Path] = typer.Option(
        DEFAULT_DATA_DIR,
        "--data-dir", "-d",
        help="Index directory"
    )
):
    """Show index statistics."""
    db_path = get_db_path(data_dir)
    
    if not db_path.exists():
        console.print("❌ Index not found. Run 'memory-grep init' first.")
        raise typer.Exit(1)
    
    try:
        db = MemoryDatabase(db_path)
        stats = db.get_stats()
        
        console.print(Panel.fit(
            Text.assemble(
                ("Index Statistics\n", "bold"),
                (f"Documents: {stats['documents']}\n", ""),
                (f"Chunks: {stats['chunks']}", "")
            )
        ))
        
        db.close()
        
    except Exception as e:
        console.print(f"❌ Failed to get stats: {e}")
        raise typer.Exit(1)


def main():
    """Main entry point."""
    app()


if __name__ == "__main__":
    main()
