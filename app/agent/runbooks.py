from pathlib import Path
import numpy as np
from fastembed import TextEmbedding

MIN_SCORE = 0.6  
RUNBOOKS_DIR = Path(__file__).parents[2] / "runbooks"
model = TextEmbedding("BAAI/bge-small-en-v1.5")
docs = [p.read_text() for p in sorted(RUNBOOKS_DIR.glob("*.md"))]
doc_vectors = np.array(list(model.embed(docs)))    # one vector per file

def search(query: str, k: int = 2) -> list[tuple[float, str]]:
    query_vector = next(iter(model.query_embed(query)))
    scores = doc_vectors @ query_vector            # higher = closer in meaning
    best = np.argsort(scores)[::-1][:k]            # positions of the top k
    return [(float(scores[i]), docs[i]) for i in best if scores[i] >= MIN_SCORE]