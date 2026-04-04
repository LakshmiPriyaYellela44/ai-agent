import os
from app.rag.chunker import chunk_code
from app.rag.embedder import embed
from app.db.session import SessionLocal
from app.db.models import CodeChunk
import logging

logger = logging.getLogger(__name__)

# File extensions to index
SUPPORTED_EXTENSIONS = {
    '.py', '.js', '.ts', '.tsx', '.jsx', '.java', '.cpp', '.c', '.cs',
    '.go', '.rs', '.rb', '.php', '.swift', '.kt', '.scala', '.r',
    '.sql', '.json', '.yaml', '.yml', '.xml', '.html', '.css', '.scss',
    '.sh', '.bash', '.gradle', '.maven', '.toml', '.ini', '.conf'
}


def index_repo(path, repo):
    """
    Index a repository for RAG.
    
    Checks if repo is already indexed:
    - If YES: Skip re-indexing, use existing embeddings
    - If NO: Index all supported code files and store embeddings
    
    Supported file types: Python, JavaScript, TypeScript, Java, C++, Go, Rust, etc.
    """
    db = SessionLocal()
    
    # Check if this repo is already indexed
    existing = db.query(CodeChunk).filter_by(repo=repo).first()
    
    if existing:
        logger.info(f"ℹ️  Repository already indexed: {repo}")
        chunk_count = db.query(CodeChunk).filter_by(repo=repo).count()
        logger.info(f"   Found {chunk_count} existing chunks")
        logger.info(f"   Skipping re-indexing (set FORCE_REINDEX=true to force)")
        db.close()
        return  # Skip indexing

    logger.info(f"🔍 Indexing new repository: {repo}")
    logger.info(f"   Supporting: {', '.join(SUPPORTED_EXTENSIONS)}")
    
    indexed_files = 0
    total_chunks = 0
    skipped_files = 0
    
    for root, dirs, files in os.walk(path):
        # Skip common non-code directories
        dirs[:] = [d for d in dirs if d not in ['.git', 'node_modules', '__pycache__', 'venv', '.env', 'dist', 'build']]
        
        for file in files:
            # Check if file extension is supported
            _, ext = os.path.splitext(file)
            if ext.lower() not in SUPPORTED_EXTENSIONS:
                continue
            
            full_path = os.path.join(root, file)
            
            try:
                with open(full_path, "r", encoding='utf-8', errors="ignore") as f:
                    code = f.read()
                
                # Skip empty files
                if not code.strip():
                    skipped_files += 1
                    continue
                
                # Skip very large files (>100KB)
                if len(code) > 100000:
                    logger.debug(f"⏭️  Skipping large file: {file} ({len(code)} bytes)")
                    skipped_files += 1
                    continue
                
                chunks = chunk_code(code)
                
                # Skip if no chunks were created
                if not chunks:
                    skipped_files += 1
                    continue
                
                vectors = embed(chunks)
                
                for chunk_text, vector in zip(chunks, vectors):
                    content_hash = CodeChunk.generate_hash(chunk_text)
                    
                    # Check for duplicate content in this repo
                    duplicate = db.query(CodeChunk).filter_by(
                        repo=repo,
                        content_hash=content_hash
                    ).first()
                    
                    if not duplicate:
                        db.add(CodeChunk(
                            repo=repo,
                            file_path=full_path,
                            content=chunk_text,
                            embedding=vector,
                            content_hash=content_hash
                        ))
                        total_chunks += 1
                
                indexed_files += 1
                logger.debug(f"   📄 {file}: {len(chunks)} chunks, {len(code)} bytes")
            
            except Exception as e:
                logger.warning(f"⚠️  Error processing {full_path}: {str(e)}")
                skipped_files += 1
                continue

    db.commit()
    
    # Log final stats
    final_chunk_count = db.query(CodeChunk).filter_by(repo=repo).count()
    logger.info(f"   ✅ Indexed COMPLETE:")
    logger.info(f"      📁 Files: {indexed_files}")
    logger.info(f"      📊 Total chunks: {final_chunk_count}")
    logger.info(f"      ⏭️  Skipped: {skipped_files}")
    logger.info(f"      🏆 Ready for RAG retrieval")
    
    db.close()
