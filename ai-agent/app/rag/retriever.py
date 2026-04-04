import numpy as np
from app.db.session import SessionLocal
from app.db.models import CodeChunk
from app.rag.embedder import embed


def sim(a, b):
    """Calculate cosine similarity between two vectors"""
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    
    if norm_a == 0 or norm_b == 0:
        return 0.0
    
    return np.dot(a, b) / (norm_a * norm_b)


def retrieve(query, top_k=10, max_results=5):
    """
    Retrieve relevant code chunks using semantic similarity.
    
    Args:
        query: The query text (typically from ticket description)
        top_k: Number of top candidates to evaluate (before filtering)
        max_results: Number of results to return
    
    Returns:
        List of code chunks sorted by relevance
    """
    db = SessionLocal()
    
    try:
        # Embed the query
        query_embedding = embed([query])[0]
        
        # Get all chunks from database
        chunks = db.query(CodeChunk).all()
        
        if not chunks:
            logger.warning(f"⚠️  No code chunks found in database. Make sure to index a repository first.")
            return []
        
        # Calculate similarity for all chunks
        scored = []
        for chunk in chunks:
            score = sim(query_embedding, chunk.embedding)
            scored.append((score, chunk.content))
        
        # Sort by score (descending)
        scored.sort(reverse=True, key=lambda x: x[0])
        
        # Return top results
        results = [content for score, content in scored[:min(max_results, len(scored))]]
        
        # Log retrieval stats
        import logging
        logger = logging.getLogger(__name__)
        if scored:
            best_score = scored[0][0]
            logger.debug(f"   📊 Retrieved {len(results)} chunks")
            logger.debug(f"      Best match score: {best_score:.2f}")
            logger.debug(f"      From {len(chunks)} total chunks")
        
        db.close()
        return results
    
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"❌ Error during retrieval: {str(e)}")
        db.close()
        return []
