"""Calculations derived only from real model scores."""

BIN_EDGES = [i / 10 for i in range(11)]


def summarize(scores: list[float]) -> dict:
    if not scores:
        return {"total_faces": 0, "average_confidence": None,
                "highest_confidence": None, "lowest_confidence": None}
    return {"total_faces": len(scores),
            "average_confidence": round(sum(scores) / len(scores), 4),
            "highest_confidence": round(max(scores), 4),
            "lowest_confidence": round(min(scores), 4)}


def distribution(scores) -> list[dict]:
    counts = [0] * 10
    for score in scores:
        counts[min(9, max(0, int(score * 10)))] += 1
    return [{"label": f"{i * 10}-{(i + 1) * 10}%", "count": count} for i, count in enumerate(counts)]


def compare_thresholds(scores: list[float], thresholds: list[float]) -> list[dict]:
    """Filter the scores of ONE inference run at the lowest threshold.

    NMS is greedy from the highest score down, so a box can only be suppressed by
    a higher-scoring box. Filtering afterwards therefore gives the same result as
    running inference at that threshold (tests/test_detector.py verifies this).
    """
    return [{"threshold": t, **summarize([s for s in scores if s > t])} for t in thresholds]
