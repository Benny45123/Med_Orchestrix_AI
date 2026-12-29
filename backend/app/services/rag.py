from collections import Counter
import math
from pathlib import Path
import re
from sqlalchemy import text
from sqlalchemy.orm import Session

TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_\-\.]+")
STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "had", "not", "but", "can", "will", "shall", "must", "may",
    "into", "over", "under", "all", "any", "per", "via", "when", "where", "which",
    "what", "how", "does", "our", "policy", "say", "about", "tell", "hospital",
}

_SOP_CACHE: dict[str, object] = {}


def _tokenize(raw: str) -> list[str]:
    return [t for t in TOKEN_RE.findall(raw.lower()) if len(t) > 1 and t not in STOPWORDS]


def _char_ngrams(raw: str) -> Counter[str]:
    cleaned = f" {' '.join(raw.lower().split())} "
    counts: Counter[str] = Counter()
    for n in (3, 4, 5):
        if len(cleaned) < n:
            continue
        for i in range(len(cleaned) - n + 1):
            gram = cleaned[i : i + n]
            if gram.strip():
                counts[gram] += 1
    return counts


def _chunk_markdown(policy_code: str, title: str, category: str, body: str) -> list[dict[str, object]]:
    sections: list[tuple[str, str]] = []
    current_heading = "Overview"
    buf: list[str] = []

    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            if buf:
                sections.append((current_heading, "\n".join(buf).strip()))
                buf = []
            current_heading = stripped.lstrip("#").strip() or "Overview"
        else:
            buf.append(line)
    if buf:
        sections.append((current_heading, "\n".join(buf).strip()))

    chunks: list[dict[str, object]] = []
    chunk_idx = 0
    for heading, content in sections:
        words = content.split()
        if not words:
            continue
        window, step = 160, 130
        for start in range(0, len(words), step):
            piece = " ".join(words[start : start + window]).strip()
            if not piece:
                continue
            chunk_idx += 1
            full_text = f"{policy_code} {title} {category} {heading} {piece}"
            chunks.append(
                {
                    "chunk_id": f"{policy_code}#c{chunk_idx}",
                    "policy_code": policy_code,
                    "title": title,
                    "category": category,
                    "section": heading,
                    "citation": f"[{policy_code} § {heading}]",
                    "text": piece,
                    "tokens": _tokenize(full_text),
                    "ngrams": _char_ngrams(full_text),
                }
            )
            if start + window >= len(words):
                break
    return chunks


def _load_from_disk() -> list[dict[str, str]]:
    repo_root = Path(__file__).resolve().parents[3]
    policy_dirs = [p for p in repo_root.rglob("rag_policies") if p.is_dir()]
    for folder in policy_dirs:
        md_files = sorted(folder.glob("*.md"))
        if not md_files:
            continue
        loaded: list[dict[str, str]] = []
        for md in md_files:
            raw = md.read_text(encoding="utf-8", errors="ignore").strip()
            if not raw:
                continue
            first_line = next((ln.lstrip("# ").strip() for ln in raw.splitlines() if ln.strip()), md.stem)
            code_match = re.search(r"(SOP-[A-Z]+-\d+)", md.stem.upper()) or re.search(r"(SOP-[A-Z]+-\d+)", raw.upper())
            code = code_match.group(1) if code_match else md.stem.upper()
            loaded.append(
                {
                    "policy_code": code,
                    "title": first_line,
                    "category": "Hospital SOP",
                    "body": raw,
                }
            )
        if loaded:
            return loaded
    return []


def _build_index(policies: list[dict[str, str]]) -> dict[str, object]:
    chunks: list[dict[str, object]] = []
    for p in policies:
        chunks.extend(_chunk_markdown(p["policy_code"], p["title"], p["category"], p["body"]))

    n_docs = len(chunks)
    token_df: Counter[str] = Counter()
    ngram_df: Counter[str] = Counter()
    doc_lens: list[int] = []

    for ch in chunks:
        toks = ch["tokens"]
        doc_lens.append(len(toks))
        for t in set(toks):
            token_df[t] += 1
        for g in ch["ngrams"].keys():
            ngram_df[g] += 1

    avgdl = sum(doc_lens) / max(n_docs, 1)
    ngram_idf = {g: math.log((1.0 + n_docs) / (1.0 + df)) + 1.0 for g, df in ngram_df.items()}

    tfidf_vecs: list[dict[str, float]] = []
    tfidf_norms: list[float] = []
    for ch in chunks:
        vec = {g: (1.0 + math.log(cnt)) * ngram_idf[g] for g, cnt in ch["ngrams"].items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        tfidf_vecs.append(vec)
        tfidf_norms.append(norm)

    return {
        "policies": policies,
        "chunks": chunks,
        "n_docs": n_docs,
        "token_df": token_df,
        "doc_lens": doc_lens,
        "avgdl": avgdl,
        "ngram_idf": ngram_idf,
        "tfidf_vecs": tfidf_vecs,
        "tfidf_norms": tfidf_norms,
    }


def invalidate_policy_cache() -> None:
    _SOP_CACHE.clear()


def _get_or_build_index(db: Session | None) -> tuple[dict[str, object], bool]:
    if _SOP_CACHE.get("index"):
        return _SOP_CACHE["index"], True

    policies: list[dict[str, str]] = []
    if db is not None:
        try:
            rows = (
                db.execute(
                    text(
                        """
                        SELECT policy_code, title, category, content_markdown
                        FROM hospital_policies_sops
                        ORDER BY policy_code ASC
                        """
                    )
                )
                .mappings()
                .all()
            )
            for r in rows:
                body = str(r.get("content_markdown") or "").strip()
                if body:
                    policies.append(
                        {
                            "policy_code": str(r["policy_code"]),
                            "title": str(r["title"]),
                            "category": str(r.get("category") or "Hospital SOP"),
                            "body": body,
                        }
                    )
        except Exception:
            db.rollback()
            policies = []

    if not policies:
        policies = _load_from_disk()

    idx = _build_index(policies)
    if policies:
        _SOP_CACHE["index"] = idx
    return idx, False


def load_policies(db: Session | None) -> list[dict[str, str]]:
    idx, _ = _get_or_build_index(db)
    return list(idx["policies"])


def search_policies(
    db: Session | None,
    query: str,
    *,
    top_k: int = 3,
    category: str | None = None,
    mode: str = "hybrid_rrf",
) -> dict[str, object]:
    idx, cache_hit = _get_or_build_index(db)
    policies: list[dict[str, str]] = idx["policies"]
    chunks: list[dict[str, object]] = idx["chunks"]

    q_tokens = _tokenize(query)
    if not chunks or not q_tokens:
        return {
            "query": query,
            "mode": mode,
            "cache_hit": cache_hit,
            "total_policies": len(policies),
            "total_chunks": len(chunks),
            "confidence_tier": "INCORRECT",
            "abstained": True,
            "abstention_reason": "Query contains no searchable clinical or operational policy terms.",
            "results": [],
        }

    n_docs: int = idx["n_docs"]
    token_df: Counter[str] = idx["token_df"]
    doc_lens: list[int] = idx["doc_lens"]
    avgdl: float = idx["avgdl"]
    ngram_idf: dict[str, float] = idx["ngram_idf"]
    tfidf_vecs: list[dict[str, float]] = idx["tfidf_vecs"]
    tfidf_norms: list[float] = idx["tfidf_norms"]

    q_counts = Counter(q_tokens)
    q_ngrams = _char_ngrams(query)
    q_vec = {g: (1.0 + math.log(cnt)) * ngram_idf[g] for g, cnt in q_ngrams.items() if g in ngram_idf}
    q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

    cat_filter = category.strip().lower() if category else None
    k1, b = 1.5, 0.75
    bm25_scores: dict[int, float] = {}
    char_scores: dict[int, float] = {}
    overlaps: dict[int, float] = {}

    for i, ch in enumerate(chunks):
        if cat_filter and cat_filter not in str(ch["category"]).lower():
            continue
        tf = Counter(ch["tokens"])
        bm25 = 0.0
        for term, qf in q_counts.items():
            if term not in tf:
                continue
            idf = math.log(1.0 + (n_docs - token_df[term] + 0.5) / (token_df[term] + 0.5))
            freq = tf[term]
            denom = freq + k1 * (1.0 - b + b * (doc_lens[i] / max(avgdl, 1.0)))
            bm25 += qf * idf * ((freq * (k1 + 1.0)) / max(denom, 1e-9))

        overlap = len(set(q_tokens) & set(tf.keys())) / max(len(set(q_tokens)), 1)
        dot = sum(val * tfidf_vecs[i].get(g, 0.0) for g, val in q_vec.items())
        cosine = dot / (q_norm * tfidf_norms[i]) if q_vec else 0.0

        bm25_scores[i] = bm25
        char_scores[i] = cosine
        overlaps[i] = overlap

    bm25_ranked = sorted([i for i, s in bm25_scores.items() if s > 0], key=lambda i: bm25_scores[i], reverse=True)
    char_ranked = sorted([i for i, s in char_scores.items() if s > 0.02], key=lambda i: char_scores[i], reverse=True)

    bm25_rank_map = {doc_i: r for r, doc_i in enumerate(bm25_ranked, 1)}
    char_rank_map = {doc_i: r for r, doc_i in enumerate(char_ranked, 1)}

    candidate_ids = set(bm25_ranked[:15]) | (set(char_ranked[:15]) if mode == "hybrid_rrf" else set())
    rrf_k = 60
    scored: list[tuple[float, int]] = []
    for i in candidate_ids:
        if mode == "bm25_only":
            final = bm25_scores.get(i, 0.0)
        else:
            r_b = (1.0 / (rrf_k + bm25_rank_map[i])) if i in bm25_rank_map else 0.0
            r_c = (1.0 / (rrf_k + char_rank_map[i])) if i in char_rank_map else 0.0
            final = (1.25 * r_b) + (1.0 * r_c) + (0.004 * overlaps.get(i, 0.0))
        if final > 0:
            scored.append((round(final, 6), i))

    scored.sort(key=lambda item: item[0], reverse=True)

    top_bm25 = max((bm25_scores.get(i, 0.0) for _, i in scored[:3]), default=0.0)
    top_cos = max((char_scores.get(i, 0.0) for _, i in scored[:3]), default=0.0)
    top_overlap = max((overlaps.get(i, 0.0) for _, i in scored[:3]), default=0.0)

    if (top_bm25 >= 2.4 and top_overlap >= 0.30) or (top_cos >= 0.16 and top_overlap >= 0.34):
        confidence_tier = "CORRECT"
        abstained = False
        abstention_reason = None
    elif top_bm25 >= 1.6 and top_overlap >= 0.25:
        confidence_tier = "AMBIGUOUS"
        abstained = False
        abstention_reason = "Partial SOP match found; clinician or administrator verification advised."
    else:
        confidence_tier = "INCORRECT"
        abstained = True
        abstention_reason = "No hospital SOP in the 15-policy corpus meets the confidence threshold for this query."

    results = []
    if not abstained:
        for rank, (score, doc_i) in enumerate(scored[:top_k], 1):
            ch = chunks[doc_i]
            results.append(
                {
                    "rank": rank,
                    "score": score,
                    "bm25_score": round(bm25_scores.get(doc_i, 0.0), 4),
                    "char_cosine": round(char_scores.get(doc_i, 0.0), 4),
                    "policy_code": ch["policy_code"],
                    "title": ch["title"],
                    "category": ch["category"],
                    "section": ch["section"],
                    "citation": ch["citation"],
                    "snippet": ch["text"],
                }
            )

    return {
        "query": query,
        "mode": mode,
        "cache_hit": cache_hit,
        "total_policies": len(policies),
        "total_chunks": len(chunks),
        "confidence_tier": confidence_tier,
        "abstained": abstained,
        "abstention_reason": abstention_reason,
        "results": results,
    }
