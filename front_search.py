"""Conservative reranking for one upright, manually framed card only."""
import numpy as np


def rank_front(front, choices):
    from geometry import locate
    import faiss
    faiss.omp_set_num_threads(2)
    try:
        candidates = locate(front, constrained=True)
    except (OSError, RuntimeError):
        # A partial catalog can still serve the embedding-only ranking.
        return choices
    target = np.float32([[0, 0], [210, 0], [210, 294], [0, 294]])
    for hits, key, quad in candidates:
        if hits >= 6 and np.max(np.abs((quad - target) / [210, 294])) <= .22:
            code = key.split("_")[0]
            return list(dict.fromkeys([code, *choices]))[:6]
    return choices
