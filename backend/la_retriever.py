"""TF-IDF retrieval over the Nogic-LA knowledge corpus and Q&A examples.

`retrieve_la_context` searches the module-level `_RULES` and `_QAS` lists,
which are loaded once at import time and indexed with scikit-learn's
`TfidfVectorizer`. Every stage prints a `[RAG-INIT]` / `[RAG-SEARCH]` line to
stderr so the terminal shows whether the corpus loaded and what matched.
"""

import json
import sys
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent / "data"
CORPUS_PATH = DATA_DIR / "nogic_la_corpus.json"
QA_PATH = DATA_DIR / "nogic_la_qa.json"
DYNAMIC_QA_PATH = DATA_DIR / "nogic_la_dynamic_qa.json"

RULE_LIMIT = 3
RULE_THRESHOLD = 0.02  # Small corpora often produce low cosine scores.
QA_LIMIT = 2
QA_THRESHOLD = 0.1

LA_PROMPT_HEADER = (
    "You are a senior landscape architecture expert. Use the following "
    "internal knowledge as your own expertise. Answer using the specific "
    "dimensions and rules below."
)
RULES_HEADING = "### TECHNICAL RULES:"
EXAMPLES_HEADING = "### EXPERT Q&A EXAMPLES:"
QUESTION_HEADING = "### USER QUESTION:"

Index = tuple[Any, Any] | None

_RULES: list[dict[str, Any]] = []
_STATIC_QAS: list[dict[str, Any]] = []
_LEARNED_QAS: list[dict[str, Any]] = []
_QAS: list[dict[str, Any]] = []
_rule_index: Index = None
_qa_index: Index = None
_sklearn_warned = False
_dynamic_mtime = -1.0


def _log(message: str) -> None:
    print(f"LA retriever: {message}", file=sys.stderr, flush=True)


def _load_records(path: Path, field: str) -> list[dict[str, Any]]:
    """Read a JSON array of objects that carry a non-empty `field`."""
    if not path.exists():
        print(
            f"[RAG-INIT] WARNING: file {path.name} not found",
            file=sys.stderr,
            flush=True,
        )
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        _log(f"cannot read {path.name} ({error}); returning no matches.")
        return []
    if not isinstance(payload, list):
        _log(f"{path.name} is not a JSON array; returning no matches.")
        return []
    return [
        item
        for item in payload
        if isinstance(item, dict)
        and isinstance(item.get(field), str)
        and item[field].strip()
    ]


def _build_index(documents: list[str]) -> Index:
    """Fit a TF-IDF vectorizer, or return None when it cannot be built."""
    global _sklearn_warned
    if not documents:
        return None
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
    except ImportError:
        if not _sklearn_warned:
            _sklearn_warned = True
            _log(
                "scikit-learn is not installed; LA knowledge injection is "
                "disabled. Run `pip install -r backend/requirements.txt`."
            )
        return None
    try:
        vectorizer = TfidfVectorizer()
        matrix = vectorizer.fit_transform(documents)
    except ValueError as error:
        _log(f"cannot build the TF-IDF index ({error}).")
        return None
    return vectorizer, matrix


def _rank(
    index: Index,
    records: list[dict[str, Any]],
    query: str,
    limit: int,
    threshold: float,
) -> tuple[list[dict[str, Any]], list[float]]:
    """Return (records above threshold, top three raw cosine scores)."""
    if index is None or not records or not query.strip():
        return [], []
    vectorizer, matrix = index
    try:
        query_vector = vectorizer.transform([query])
    except ValueError as error:
        _log(f"cannot vectorize the query ({error}).")
        return [], []
    scores = (matrix @ query_vector.T).toarray().ravel()
    top_scores = [
        round(float(score), 4) for score in sorted(scores, reverse=True)[:3]
    ]
    ranked = sorted(
        (
            (float(score), position)
            for position, score in enumerate(scores)
            if score > threshold
        ),
        reverse=True,
    )
    return [records[position] for _, position in ranked[:limit]], top_scores


def _init() -> None:
    """Load the corpus and Q&A files once, at import time."""
    global _RULES, _STATIC_QAS, _LEARNED_QAS, _QAS, _rule_index, _qa_index, _dynamic_mtime
    _RULES = _load_records(CORPUS_PATH, "rule")
    _STATIC_QAS = _load_records(QA_PATH, "question")
    _dynamic_mtime = _file_mtime()
    _LEARNED_QAS = _load_records(DYNAMIC_QA_PATH, "question")
    _QAS = _STATIC_QAS + _LEARNED_QAS
    _rule_index = _build_index([item["rule"] for item in _RULES])
    _qa_index = _build_index([item["question"] for item in _QAS])
    print(
        f"[RAG-INIT] Loaded {len(_RULES)} rules, {len(_STATIC_QAS)} static QAs, "
        f"{len(_LEARNED_QAS)} learned QAs",
        file=sys.stderr,
        flush=True,
    )


def _file_mtime() -> float:
    """The dynamic store's mtime, or -1.0 while it is unreadable."""
    try:
        return DYNAMIC_QA_PATH.stat().st_mtime
    except OSError:
        return -1.0


def _refresh_dynamic_qas() -> None:
    """Re-index the learned Q&As after `subconscious.py` writes to them."""
    global _LEARNED_QAS, _QAS, _qa_index, _dynamic_mtime
    mtime = _file_mtime()
    if mtime == _dynamic_mtime:
        return
    _dynamic_mtime = mtime
    _LEARNED_QAS = _load_records(DYNAMIC_QA_PATH, "question")
    _QAS = _STATIC_QAS + _LEARNED_QAS
    _qa_index = _build_index([item["question"] for item in _QAS])


_init()


def retrieve_la_context(
    query: str, top_k: int = 3
) -> dict[str, list[dict[str, Any]]]:
    """Return the top `top_k` rules and expert Q&A examples for `query`."""
    _refresh_dynamic_qas()
    rules, top_scores = _rank(_rule_index, _RULES, query, top_k, RULE_THRESHOLD)
    examples, _ = _rank(_qa_index, _QAS, query, QA_LIMIT, QA_THRESHOLD)
    print(
        f"[RAG-SEARCH] Query: '{query}' | rules={len(_RULES)}, "
        f"qas={len(_QAS)} | top_scores={top_scores}",
        file=sys.stderr,
        flush=True,
    )
    return {"rules": rules, "examples": examples}


def retrieve_la_knowledge(
    query: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Backward-compatible (rules, examples) view of `retrieve_la_context`."""
    context = retrieve_la_context(query)
    return context["rules"], context["examples"]


def _rule_line(item: dict[str, Any]) -> str:
    rule = item["rule"]
    context = str(item.get("context") or "").strip()
    if context:
        return f"- {rule} (context: {context})"
    return f"- {rule}"


def format_la_context(
    context: dict[str, list[dict[str, Any]]], query: str
) -> str:
    """Build the injected knowledge block for the prompt, or ''."""
    rules = context.get("rules") or []
    examples = context.get("examples") or []
    if not rules and not examples:
        return ""
    sections = [LA_PROMPT_HEADER]
    if rules:
        rule_lines = "\n".join(_rule_line(item) for item in rules)
        sections.append(f"{RULES_HEADING}\n{rule_lines}")
    if examples:
        qa_block = "\n\n".join(
            f"Q: {item['question']}\nA: {item.get('answer') or ''}".rstrip()
            for item in examples
        )
        sections.append(f"{EXAMPLES_HEADING}\n{qa_block}")
    sections.append(f"{QUESTION_HEADING}\n{query}")
    return "\n\n".join(sections)


def build_la_knowledge_prompt(query: str) -> str:
    """Backward-compatible prompt builder over `retrieve_la_context`."""
    return format_la_context(retrieve_la_context(query), query)
