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
}


def _tokenize(raw: str) -> list[str]:
    return [t for t in TOKEN_RE.findall(raw.lower()) if len(t) > 1 and t not in STOPWORDS]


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
            chunks.append(
                {
                    "chunk_id": f"{policy_code}#c{chunk_idx}",
                    "policy_code": policy_code,
                    "title": title,
                    "category": category,
                    "section": heading,
                    "citation": f"[{policy_code} § {heading}]",
                    "text": piece,
                    "tokens": _tokenize(f"{policy_code} {title} {category} {heading} {piece}"),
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


def load_policies(db: Session) -> list[dict[str, str]]:
    policies: list[dict[str, str]] = []
    try:
        table_row = (
            db.execute(
                text(
                    """
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = 'public'
                      AND table_name IN ('policy_documents', 'hospital_policies', 'sop_documents', 'rag_policies')
                    LIMIT 1
                    """
                )
            )
            .mappings()
            .first()
        )
        if table_row:
            tname = str(table_row["table_name"])
            rows = db.execute(text(f"SELECT * FROM {tname}")).mappings().all()
            for idx, r in enumerate(rows, 1):
                d = dict(r)
                code = str(
                    d.get("policy_code")
                    or d.get("sop_code")
                    or d.get("document_code")
                    or d.get("policy_id")
                    or f"SOP-{idx:03d}"
                )
                title = str(d.get("title") or d.get("policy_title") or d.get("document_title") or code)
                category = str(d.get("category") or d.get("department") or d.get("domain") or "Hospital SOP")
                body = str(
                    d.get("content")
                    or d.get("policy_text")
                    or d.get("markdown_content")
                    or d.get("body")
                    or d.get("summary")
                    or ""
                )
                if body.strip():
                    policies.append({"policy_code": code, "title": title, "category": category, "body": body})
    except Exception:
        db.rollback()
        policies = []

    disk_policies = _load_from_disk()
    if disk_policies and (not policies or sum(len(p["body"]) for p in disk_policies) > sum(len(p["body"]) for p in policies)):
        return disk_policies
    return policies


def search_policies(
    db: Session,
    query: str,
    *,
    top_k: int = 3,
    category: str | None = None,
) -> dict[str, object]:
    policies = load_policies(db)
    if category:
        cat_q = category.strip().lower()
        policies = [p for p in policies if cat_q in p["category"].lower()]

    chunks: list[dict[str, object]] = []
    for p in policies:
        chunks.extend(_chunk_markdown(p["policy_code"], p["title"], p["category"], p["body"]))

    q_tokens = _tokenize(query)
    if not chunks or not q_tokens:
        return {"query": query, "total_policies": len(policies), "total_chunks": len(chunks), "results": []}

    n_docs = len(chunks)
    df: Counter[str] = Counter()
    doc_lens: list[int] = []
    for ch in chunks:
        toks = ch["tokens"]
        doc_lens.append(len(toks))
        for tok in set(toks):
            df[tok] += 1
    avgdl = sum(doc_lens) / max(n_docs, 1)

    k1, b = 1.5, 0.75
    scored: list[tuple[float, dict[str, object]]] = []
    q_counts = Counter(q_tokens)

    for ch, dl in zip(chunks, doc_lens):
        tf = Counter(ch["tokens"])
        bm25 = 0.0
        for term, qf in q_counts.items():
            if term not in tf:
                continue
            idf = math.log(1.0 + (n_docs - df[term] + 0.5) / (df[term] + 0.5))
            freq = tf[term]
            denom = freq + k1 * (1.0 - b + b * (dl / max(avgdl, 1.0)))
            bm25 += qf * idf * ((freq * (k1 + 1.0)) / max(denom, 1e-9))

        overlap_bonus = len(set(q_tokens) & set(tf.keys())) / max(len(set(q_tokens)), 1)
        score = round(bm25 + 0.35 * overlap_bonus, 4)
        if score > 0:
            scored.append((score, ch))

    scored.sort(key=lambda item: item[0], reverse=True)
    results = [
        {
            "rank": rank,
            "score": score,
            "policy_code": ch["policy_code"],
            "title": ch["title"],
            "category": ch["category"],
            "section": ch["section"],
            "citation": ch["citation"],
            "snippet": ch["text"],
        }
        for rank, (score, ch) in enumerate(scored[:top_k], 1)
    ]
    return {
        "query": query,
        "total_policies": len(policies),
        "total_chunks": len(chunks),
        "results": results,
    }
