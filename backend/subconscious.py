"""Nogic Subconscious: background continuous learning for the local corpus.

A background cycle after five idle minutes turns three random corpus rules
into judged Q&A pairs stored in `nogic_la_dynamic_qa.json` (FIFO-capped);
`enable_subconscious` and `subconscious_batch_size` (5/10/20) come from
SQLite settings. The chat pipeline distills successful chats into the same
store. Cycles print `[SUBCONSCIOUS]` stderr lines and bracket themselves with
`learning_active` stdout events for the Sidebar indicator.
"""

import json
import random
import re
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from math import sqrt
from pathlib import Path
from typing import Any

import ollama

from db_learning import get_learning_setting, save_learned_qa

CORPUS_PATH = Path(__file__).resolve().parent / "data" / "nogic_la_corpus.json"
CHECK_SECONDS = 60  # The idle gate is polled once a minute.
IDLE_SECONDS = 300  # A cycle needs five minutes without a chat request.
CYCLE_SECONDS = 600  # Cycles are at least ten minutes apart.
RULES_PER_CYCLE = 3
ENABLED_DEFAULT = "true"
BATCH_SIZE_DEFAULT = "5"
BATCH_SIZE_OPTIONS = (5, 10, 20)  # Mirrors SUBCONSCIOUS_BATCH_SIZES in the UI.
GENERATION_DELAY_SECONDS = 1.0  # Keeps a batch from choking Ollama.
GENERATE_MODEL_DEFAULT = "qwen3:1.7b"
JUDGE_MODEL_DEFAULT = "qwen3:4b"
GENERATE_OPTIONS = {"temperature": 0.3, "num_predict": 512}
JUDGE_OPTIONS = {"temperature": 0, "num_predict": 640}
VERDICT_RE = re.compile(r"\b(?:YES|NO)\b", re.IGNORECASE)
SCORE_RE = re.compile(r'"score"\s*:\s*([1-5])', re.IGNORECASE)

GENERATE_PROMPT = (
    'You are generating a training Q&A pair for a landscape architecture knowledge base.\n\n'
    "Source topic: {topic}\n\n"
    "Source rules (ALL from this single topic - do NOT reference other topics):\n"
    "{rules}\n\n"
    'Task: Write ONE realistic question a landscape architect might ask about "{topic}".\n'
    "Then write a concise answer that uses ONLY the facts in the source rules above.\n\n"
    "CRITICAL CONSTRAINTS:\n"
    "- The question MUST be about {topic} only\n"
    "- The answer MUST only mention facts from the source rules\n"
    "- Do NOT mention valve boxes, lighting, pools, playgrounds, irrigation, or any "
    "topic other than {topic} unless explicitly in the source rules\n"
    "- Do NOT hallucinate dimensions or standards not in the source rules\n\n"
    'Output format (JSON only, no markdown): '
    '{{"question": "...", "answer": "..."}}'
)
SYNTHESIS_JUDGE_PROMPT = (
    "Rate this Q&A 1-5 on topic coherence (question and answer are about the same "
    "single topic), grounding (answer uses facts from the source rules), specificity "
    "(concrete dimensions/standards), and realism (a landscape architect might ask). "
    'Return JSON: {{"score": int, "reasoning": str}}\n\n'
    "Source topic: {topic}\nRules:\n{rules}\n\n"
    "Question: {question}\nAnswer: {answer}"
)
DISTILL_JUDGE_PROMPT = (
    "You are a strict quality judge for landscape architecture answers. "
    "Decide whether the answer below is high-quality and accurate for its "
    "question. Reply with exactly one word: YES or NO.\n\nExamples:\n"
    "Question: What is pi?\nAnswer: Pi is approximately 3.14159. -> YES\n"
    "Question: What is the capital of France?\nAnswer: The capital of France is London. -> NO\n"
    "Question: How do I prune a rose?\nAnswer: I cannot help with that. -> NO\n\n"
    "Question: {question}\nAnswer: {answer}"
)

_last_activity = time.time()  # The app starts idle; the first chat resets it.
_last_cycle = 0.0
_disabled_noted = False  # Log the disabled state once, not on every poll.


def _log(message: str) -> None:
    print(f"[SUBCONSCIOUS] {message}", file=sys.stderr, flush=True)


def _emit(active: bool) -> None:
    print(json.dumps({"type": "learning_active", "active": active}), flush=True)


def note_chat_activity() -> None:
    """Mark the app active; the chat pipeline calls this per chat request."""
    global _last_activity
    _last_activity = time.time()


def _setting(key: str, default: str) -> str:
    return get_learning_setting(key, default)


def _model(role: str, default: str) -> str:
    return _setting(role, default)


def _is_enabled() -> bool:
    return _setting("enable_subconscious", ENABLED_DEFAULT).lower() != "false"


def _batch_size() -> int:
    """Read `subconscious_batch_size`, falling back to five Q&As per cycle."""
    try:
        size = int(_setting("subconscious_batch_size", BATCH_SIZE_DEFAULT))
    except ValueError:
        return 5
    return size if size in BATCH_SIZE_OPTIONS else 5


def _ask(
    model: str, prompt: str, options: dict[str, Any], json_mode: bool = False
) -> str:
    kwargs: dict[str, Any] = {"model": model, "prompt": prompt, "options": options}
    if json_mode:
        kwargs["format"] = "json"
    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(lambda: ollama.generate(**kwargs))
    try:
        return str(getattr(future.result(timeout=30), "response", "") or "").strip()
    except FutureTimeout:
        _log("generate timeout 30s")
        return ""
    except Exception as error:
        _log(f"generate failed ({error}).")
        return ""
    finally:
        executor.shutdown(wait=False, cancel_futures=True)


def _judge(prompt: str, models: list[str]) -> bool:
    """Return whether a model voted YES; a broken model falls through."""
    for model in dict.fromkeys(models):
        try:
            verdict = _ask(model, prompt, JUDGE_OPTIONS)
        except Exception as error:  # noqa: BLE001
            _log(f"judge model {model} failed ({error}).")
            continue
        if not verdict:
            continue
        matches = VERDICT_RE.findall(verdict)
        return bool(matches) and matches[-1].upper() == "YES"
    return False


def _load_rules() -> list[str]:
    try:
        payload = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        _log(f"cannot read the corpus ({error}).")
        return []
    if not isinstance(payload, list):
        payload = []
    return [
        str(r.get("rule") or "").strip()
        for r in payload
        if isinstance(r, dict) and r.get("rule")
    ]


def _load_rule_records() -> list[dict[str, str]]:
    try:
        payload = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        _log(f"cannot read the corpus ({error}).")
        return []
    if not isinstance(payload, list):
        return []
    return [
        {
            "topic": str(rule.get("topic") or "general").strip(),
            "rule": str(rule.get("rule") or "").strip(),
        }
        for rule in payload
        if isinstance(rule, dict) and rule.get("rule")
    ]


def _select_topic_rules(
    rule_records: list[dict[str, str]],
) -> tuple[str, list[str]] | None:
    topics: dict[str, list[str]] = defaultdict(list)
    for rule_record in rule_records:
        topics[rule_record["topic"]].append(rule_record["rule"])
    valid_topics = [
        topic for topic, topic_rules in topics.items() if len(topic_rules) >= RULES_PER_CYCLE
    ]
    if not valid_topics:
        return None
    chosen_topic = random.choice(valid_topics)
    selected = random.sample(topics[chosen_topic], RULES_PER_CYCLE)
    return chosen_topic, selected


def _check_topic_purity(answer: str, source_topic: str) -> bool:
    answer_lower = answer.lower()
    unrelated_markers = {
        "lighting": ("pool", "playground", "shrub", "irrigation", "valve"),
        "irrigation": ("lighting", "playground", "fountain", "pool"),
        "playground": ("lighting", "irrigation", "pool", "valve"),
        "pool": ("playground", "lighting", "irrigation", "shrub"),
        "drainage": ("lighting", "playground", "pool", "valve"),
        "accessibility": ("lighting", "pool", "valve"),
    }
    topic_key = source_topic.lower().split()[0]
    for forbidden in unrelated_markers.get(topic_key, ()):
        if forbidden in answer_lower:
            _log(f"Rejected: {source_topic} QA mentions {forbidden}")
            return False
    return True


def _score_qa(prompt: str, models: list[str]) -> bool:
    for model in dict.fromkeys(models):
        try:
            verdict = _ask(model, prompt, JUDGE_OPTIONS, json_mode=True)
        except Exception as error:
            _log(f"judge model {model} failed ({error}).")
            continue
        match = SCORE_RE.search(verdict)
        if match:
            return int(match.group(1)) >= 4
    return False


def _cosine(left: list[float], right: list[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    left_norm = sqrt(sum(value * value for value in left))
    right_norm = sqrt(sum(value * value for value in right))
    if not left_norm or not right_norm:
        return 0.0
    return sum(a * b for a, b in zip(left, right)) / (left_norm * right_norm)


def _semantic_duplicate(question: str) -> bool:
    model = _model("worker_librarian_model", "nomic-embed-text")
    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            response_future = executor.submit(
                lambda: ollama.embeddings(model=model, prompt=question)
            )
            response = response_future.result(timeout=30)
        left = response.get("embedding") if isinstance(response, dict) else None
        if not isinstance(left, list):
            return False
        for qa_path in (
            CORPUS_PATH.parent / "nogic_la_qa.json",
            CORPUS_PATH.parent / "nogic_la_dynamic_qa.json",
        ):
            try:
                entries = json.loads(qa_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(entries, list):
                continue
            for entry in entries:
                existing = entry.get("question") if isinstance(entry, dict) else None
                if not isinstance(existing, str) or not existing.strip():
                    continue
                try:
                    with ThreadPoolExecutor(max_workers=1) as executor:
                        existing_future = executor.submit(
                            lambda text=existing: ollama.embeddings(model=model, prompt=text)
                        )
                        existing_response = existing_future.result(timeout=30)
                    right = (
                        existing_response.get("embedding")
                        if isinstance(existing_response, dict)
                        else None
                    )
                    if isinstance(right, list) and _cosine(left, right) > 0.95:
                        return True
                except (FutureTimeout, Exception):
                    continue
    except (FutureTimeout, Exception) as error:
        _log(f"semantic dedup unavailable ({error}).")
    return False


def _parse_pair(raw: str) -> tuple[str, str] | None:
    """Extract {"question", "answer"} from a possibly fenced JSON reply."""
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        payload = json.loads(raw[start : end + 1])
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    question, answer = (
        str(payload.get(k) or "").strip() for k in ("question", "answer")
    )
    return (question, answer) if question and answer else None


def _synthesize_once(rules: list[str] | list[dict[str, str]], judges: list[str]) -> None:
    """Sample three rules from one topic, generate, verify, and save one Q&A."""
    if rules and isinstance(rules[0], dict):
        selected = _select_topic_rules(rules)
    else:
        _log("topic metadata unavailable; skipping synthesis.")
        return
    if selected is None:
        _log("no topic has enough rules for isolated synthesis.")
        return
    chosen_topic, selected_rules = selected
    block = "\n".join(f"- {rule}" for rule in selected_rules)
    print(
        f"[DIAG] Selected rules for generation: topic={chosen_topic}",
        file=sys.stderr,
        flush=True,
    )
    for selected_rule in selected_rules:
        print(
            f"  - topic={chosen_topic} | rule={selected_rule[:60]}",
            file=sys.stderr,
            flush=True,
        )
    raw = _ask(
        _model("worker_router_model", GENERATE_MODEL_DEFAULT),
        GENERATE_PROMPT.format(topic=chosen_topic, rules=block),
        GENERATE_OPTIONS,
        json_mode=True,
    )
    pair = _parse_pair(raw)
    if pair is None:
        _log("the model did not return a usable Q&A pair.")
        return
    question, answer = pair
    if not _check_topic_purity(answer, chosen_topic):
        return
    prompt = SYNTHESIS_JUDGE_PROMPT.format(
        topic=chosen_topic, rules=block, question=question, answer=answer
    )
    if not _score_qa(prompt, judges):
        _log("the judge rejected the generated Q&A.")
        return
    if _semantic_duplicate(question):
        _log("semantic dedup rejected the generated Q&A.")
        return
    if "\ufffd" in answer or "\ufffd" in question:
        _log("WARNING: replacement characters detected")
        return
    if save_learned_qa(question, answer):
        dynamic_path = CORPUS_PATH.parent / "nogic_la_dynamic_qa.json"
        try:
            saved_content = dynamic_path.read_text(encoding="utf-8")
            if "\ufffd" in saved_content:
                _log("WARNING: replacement characters detected")
        except OSError:
            _log("could not verify saved dynamic corpus encoding")
        _log(f"Added new Q&A: {question}")


def _run_cycle() -> None:
    global _last_cycle, _disabled_noted
    if not _is_enabled():
        if not _disabled_noted:
            _log("disabled in settings; waiting to be re-enabled.")
            _disabled_noted = True
        return
    _disabled_noted = False
    _last_cycle = time.time()
    batch_size = _batch_size()
    _log(f"Synthesizing Q&A from rules... ({batch_size} per cycle)")
    _emit(True)  # Start of the batch: the Sidebar badge turns on here.
    try:
        rules = _load_rule_records()
        if not rules:
            _log("the corpus is empty; skipping this cycle.")
            return
        judges = [
            _model("worker_judge_model", JUDGE_MODEL_DEFAULT),
            _model("worker_router_model", GENERATE_MODEL_DEFAULT),
        ]
        cycle_started = time.time()
        for index in range(batch_size):
            if time.time() - cycle_started > 120:
                _log("cycle timeout 120s; aborting remaining generation.")
                break
            _synthesize_once(rules, judges)
            if index < batch_size - 1:
                time.sleep(GENERATION_DELAY_SECONDS)
    except Exception as error:  # noqa: BLE001
        _log(f"cycle failed: {error}")
    finally:
        _emit(False)  # End of the batch: the Sidebar badge turns off again.


def distill_chat_qa(question: str, answer: str) -> None:
    """Keep a chat exchange when the Router judges it high-quality."""
    try:
        prompt = DISTILL_JUDGE_PROMPT.format(
            question=" ".join(question.split())[:1500],
            answer=" ".join(answer.split())[:3000],
        )
        router = _model("worker_router_model", GENERATE_MODEL_DEFAULT)
        if _judge(prompt, [router]) and save_learned_qa(question, answer):
            _log(f"Added new Q&A: {' '.join(question.split())[:120]}")
    except Exception as error:  # noqa: BLE001
        _log(f"distillation failed: {error}")


def run_forever() -> None:
    """Entry point for the daemon thread started by `main()`."""
    _log("background learner started.")
    while True:
        time.sleep(CHECK_SECONDS)
        now = time.time()
        if now - _last_activity < IDLE_SECONDS or now - _last_cycle < CYCLE_SECONDS:
            continue
        _run_cycle()
