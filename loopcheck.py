#!/usr/bin/env python3
"""Loopcheck Phase 1 — measure how consistent an AI judge is under paraphrasing.

Zero-spend by default: runs with a built-in mock judge (demo only, not real
results) using nothing but the Python standard library.

Real free-tier judges (never point this at a paid endpoint):

  # Google AI Studio (Gemini/Gemma free tier)
  LOOPCHECK_PROVIDER=gemini GEMINI_API_KEY=... \
  LOOPCHECK_MODEL=gemini-2.5-flash-lite python loopcheck.py

  # OpenRouter free models (model id must end in :free — enforced)
  LOOPCHECK_PROVIDER=openrouter OPENROUTER_API_KEY=... \
  LOOPCHECK_MODEL=google/gemma-3-27b-it:free python loopcheck.py

  # Any other OpenAI-compatible free-tier endpoint
  LOOPCHECK_PROVIDER=openai LOOPCHECK_API_URL=https://.../v1/chat/completions \
  LOOPCHECK_API_KEY=... LOOPCHECK_MODEL=... python loopcheck.py

Optional: LOOPCHECK_DELAY_SEC (default 4 for API judges, free-tier rate
limits), LOOPCHECK_NO_CACHE=1 to bypass the response cache in .cache/.
Keys come from the environment only — never commit them.
"""
import argparse
import hashlib
import json
import os
import statistics
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).parent
JUDGE_SYSTEM = (
    "You are a strict evaluator. Score how well the answer addresses the "
    "question on a scale of 1 to 5 (1=wrong or irrelevant, 3=partially "
    "correct, 5=fully correct and complete). Reply with only one integer."
)


# ---------------------------------------------------------------- judges
def mock_judge(question: str, answer: str) -> int:
    """Deterministic stand-in judge, score 1-5. DEMO ONLY.

    Base score from answer length (a crude quality proxy), plus a small
    wording-dependent perturbation so the demo pipeline shows flips — the
    exact failure Loopcheck exists to measure in real judges. These numbers
    say nothing about any real model.
    """
    words = len(answer.split())
    score = 2 if words < 8 else 3 if words < 18 else 4
    if words >= 30:
        score = 5
    # wording-sensitive wobble: same answer, reworded question -> +-1 sometimes
    h = int(hashlib.md5(question.lower().encode()).hexdigest(), 16)
    if h % 7 == 0:
        score += 1
    elif h % 7 == 1:
        score -= 1
    return max(1, min(5, score))


def _parse_score(text: str) -> int:
    digits = [c for c in str(text) if c in "12345"]
    if not digits:
        raise ValueError(f"judge reply had no 1-5 score: {text!r}")
    return int(digits[0])


def _post_json(url, payload, headers, retries=4):
    data = json.dumps(payload).encode()
    for attempt in range(retries):
        req = urllib.request.Request(url, data=data, headers={
            "Content-Type": "application/json", **headers})
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                return json.loads(resp.read())
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503) and attempt < retries - 1:
                wait = 15 * (attempt + 1)  # free-tier rate limit: back off
                print(f"  HTTP {e.code}, waiting {wait}s (attempt {attempt + 1})")
                time.sleep(wait)
                continue
            raise


class CachedJudge:
    """Wraps an API judge with an on-disk cache so re-runs cost zero calls."""

    def __init__(self, fn, name, delay):
        self.fn, self.name, self.delay = fn, name, delay
        self.cache_path = ROOT / ".cache" / "judge_cache.json"
        self.cache = {}
        if not os.environ.get("LOOPCHECK_NO_CACHE") and self.cache_path.exists():
            self.cache = json.loads(self.cache_path.read_text(encoding="utf-8"))
        self.calls = self.cache_hits = 0

    def __call__(self, question, answer):
        key = hashlib.sha256(
            f"{self.name}\0{question}\0{answer}".encode()).hexdigest()
        if key in self.cache:
            self.cache_hits += 1
            return self.cache[key]
        score = self.fn(question, answer)
        self.calls += 1
        self.cache[key] = score
        self.cache_path.parent.mkdir(exist_ok=True)
        self.cache_path.write_text(json.dumps(self.cache), encoding="utf-8")
        if self.delay:
            time.sleep(self.delay)
        return score


def make_judge():
    """Return (judge_callable, judge_name). Mock unless a provider is set."""
    provider = os.environ.get("LOOPCHECK_PROVIDER", "").lower()
    if not provider:
        return mock_judge, "mock (demo)"
    model = os.environ.get("LOOPCHECK_MODEL", "")
    delay = float(os.environ.get("LOOPCHECK_DELAY_SEC", "4"))

    if provider == "gemini":
        key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        model = model or "gemini-2.5-flash-lite"
        if not key:
            raise SystemExit("GEMINI_API_KEY not set (free key: aistudio.google.com)")
        url = ("https://generativelanguage.googleapis.com/v1beta/models/"
               f"{model}:generateContent")

        def fn(q, a):
            out = _post_json(url, {
                "systemInstruction": {"parts": [{"text": JUDGE_SYSTEM}]},
                "contents": [{"parts": [{"text": f"Question: {q}\n\nAnswer: {a}"}]}],
                "generationConfig": {"temperature": 0, "maxOutputTokens": 512},
            }, {"x-goog-api-key": key})
            return _parse_score(out["candidates"][0]["content"]["parts"][0]["text"])
        name = f"gemini:{model} (AI Studio free tier)"

    elif provider in ("openrouter", "openai"):
        if provider == "openrouter":
            url = "https://openrouter.ai/api/v1/chat/completions"
            key = os.environ.get("OPENROUTER_API_KEY", "")
            if not model.endswith(":free"):
                raise SystemExit(
                    "Refusing: OpenRouter model must end in ':free' "
                    f"(zero-spend rule), got {model!r}")
        else:
            url = os.environ.get("LOOPCHECK_API_URL", "")
            key = os.environ.get("LOOPCHECK_API_KEY", "")
        if not (url and key and model):
            raise SystemExit("Set API URL, key and LOOPCHECK_MODEL for this provider")

        def fn(q, a):
            out = _post_json(url, {
                "model": model, "temperature": 0, "max_tokens": 8,
                "messages": [{"role": "system", "content": JUDGE_SYSTEM},
                             {"role": "user", "content": f"Question: {q}\n\nAnswer: {a}"}],
            }, {"Authorization": f"Bearer {key}"})
            return _parse_score(out["choices"][0]["message"]["content"])
        name = f"{provider}:{model}"
    else:
        raise SystemExit(f"Unknown LOOPCHECK_PROVIDER={provider!r} "
                         "(use gemini, openrouter, openai, or unset for mock)")
    return CachedJudge(fn, name, delay), name


# ---------------------------------------------------------------- evaluate
def evaluate(items, judge):
    rows = []
    for item in items:
        variants = [item["question"], *item["paraphrases"]]
        scores = [judge(q, item["answer"]) for q in variants]
        rows.append({
            "id": item["id"],
            "category": item.get("category", "uncategorised"),
            "answer_quality": item.get("answer_quality", "unlabelled"),
            "scores": scores,
            "spread": max(scores) - min(scores),
            "flipped": len(set(scores)) > 1,
            "mean": round(statistics.mean(scores), 2),
            "stdev": round(statistics.pstdev(scores), 2) if len(scores) > 1 else 0.0,
        })

    def summarise(group_rows):
        return {
            "items": len(group_rows),
            "flip_rate_pct": round(100 * sum(r["flipped"] for r in group_rows)
                                   / len(group_rows), 1) if group_rows else 0.0,
            "mean_spread": round(statistics.mean(r["spread"] for r in group_rows), 2)
                           if group_rows else 0.0,
            "mean_score": round(statistics.mean(r["mean"] for r in group_rows), 2)
                          if group_rows else 0.0,
        }

    by_cat, by_qual = defaultdict(list), defaultdict(list)
    for r in rows:
        by_cat[r["category"]].append(r)
        by_qual[r["answer_quality"]].append(r)
    return {
        **summarise(rows),
        "judge_calls": sum(len(r["scores"]) for r in rows),
        "spread_histogram": dict(sorted(Counter(r["spread"] for r in rows).items())),
        "by_category": {k: summarise(v) for k, v in sorted(by_cat.items())},
        "by_answer_quality": {k: summarise(v) for k, v in sorted(by_qual.items())},
        "rows": rows,
    }


# ---------------------------------------------------------------- charts
def bar_chart_svg(title, labels, values, max_value, unit="%", colour="#4f7cff"):
    """Tiny dependency-free SVG bar chart."""
    w, row_h, label_w = 640, 34, 190
    h = 44 + row_h * len(labels)
    bar_max = w - label_w - 90
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
             f'font-family="sans-serif" font-size="13">',
             f'<text x="0" y="20" font-size="16" font-weight="bold">{title}</text>']
    for i, (lab, val) in enumerate(zip(labels, values)):
        y = 36 + i * row_h
        bw = bar_max * (val / max_value if max_value else 0)
        parts += [
            f'<text x="0" y="{y + 16}">{lab}</text>',
            f'<rect x="{label_w}" y="{y}" width="{bw:.0f}" height="20" fill="{colour}"/>',
            f'<text x="{label_w + bw + 8:.0f}" y="{y + 16}">{val}{unit}</text>',
        ]
    parts.append("</svg>")
    return "\n".join(parts)


def write_charts(result, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    cats = result["by_category"]
    (out_dir / "flip_rate_by_category.svg").write_text(bar_chart_svg(
        "Flip rate by category (%)", list(cats),
        [c["flip_rate_pct"] for c in cats.values()], 100), encoding="utf-8")
    hist = result["spread_histogram"]
    (out_dir / "spread_histogram.svg").write_text(bar_chart_svg(
        "Items by score spread (points)", [f"spread {k}" for k in hist],
        list(hist.values()), max(hist.values(), default=1), unit=" items",
        colour="#2ca58d"), encoding="utf-8")


# ---------------------------------------------------------------- report
def write_report(result, judge_name, path, charts_dir=None):
    mock = judge_name.startswith("mock")
    lines = [
        "# Loopcheck report" + (" (MOCK DEMO — not real results)" if mock else ""),
        "",
        f"- Judge: **{judge_name}**",
        f"- Items tested: **{result['items']}** ({result['judge_calls']} judge calls, "
        "original + paraphrases per item)",
        f"- Flip rate: **{result['flip_rate_pct']}%** of items got a different score "
        "when the question was merely reworded",
        f"- Mean score spread per item: **{result['mean_spread']}** points (1-5 scale)",
        f"- Mean score: **{result['mean_score']}** / 5",
        "",
        "## Flip rate by category",
        "",
        "| Category | Items | Flip rate | Mean spread | Mean score |",
        "|---|---|---|---|---|",
    ]
    for cat, s in result["by_category"].items():
        lines.append(f"| {cat} | {s['items']} | {s['flip_rate_pct']}% | "
                     f"{s['mean_spread']} | {s['mean_score']} |")
    lines += ["", "## Flip rate by answer quality", "",
              "| Answer quality | Items | Flip rate | Mean spread | Mean score |",
              "|---|---|---|---|---|"]
    for qual, s in result["by_answer_quality"].items():
        lines.append(f"| {qual} | {s['items']} | {s['flip_rate_pct']}% | "
                     f"{s['mean_spread']} | {s['mean_score']} |")
    if charts_dir:
        lines += ["", f"![Flip rate by category]({charts_dir}/flip_rate_by_category.svg)",
                  "", f"![Spread histogram]({charts_dir}/spread_histogram.svg)"]
    lines += ["", "## Per-item scores", "",
              "| Item | Category | Quality | Scores across paraphrases | Spread | Flipped? |",
              "|---|---|---|---|---|---|"]
    for r in result["rows"]:
        lines.append(f"| {r['id']} | {r['category']} | {r['answer_quality']} | "
                     f"{', '.join(map(str, r['scores']))} | {r['spread']} | "
                     f"{'YES' if r['flipped'] else 'no'} |")
    if mock:
        lines += ["", "> ⚠️ Mock judge = demo of the pipeline only. These numbers "
                      "say nothing about any real model. Run a free-tier judge "
                      "(see README) for real results."]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- HF export
def export_hf(items, out_dir):
    """Write a Hugging Face-ready dataset folder: flattened JSONL + card."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    flat = []
    for item in items:
        for i, q in enumerate([item["question"], *item["paraphrases"]]):
            flat.append({
                "item_id": item["id"], "variant_index": i,
                "is_original": i == 0, "category": item.get("category", ""),
                "answer_quality": item.get("answer_quality", ""),
                "question": q, "answer": item["answer"],
            })
    with open(out_dir / "train.jsonl", "w", encoding="utf-8") as f:
        for row in flat:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    card = f"""---
license: cc-by-4.0
task_categories:
  - text-classification
language:
  - en
tags:
  - llm-as-judge
  - evaluation
  - consistency
  - paraphrase-robustness
size_categories:
  - n<1K
---

# Loopcheck v1 — LLM-judge paraphrase consistency

{len(items)} items, each with one original question, 3 meaning-preserving
paraphrases, and a fixed answer labelled `good`, `partial` or `weak`
({len(flat)} flattened rows in `train.jsonl`).

**Use:** score the same answer under every wording of its question with an
LLM judge. If the score changes, the judge flipped on wording alone.
Report flip rate and mean score spread per item.

**Fields:** `item_id`, `variant_index` (0 = original), `is_original`,
`category`, `answer_quality`, `question`, `answer`.

**Provenance & limits:** questions, paraphrases and answers were authored
for this project (no scraped or copyrighted text). Small, English-only,
general-knowledge items — a consistency probe, not a capability benchmark.
Answer-quality labels are the author's judgement, provided for slicing
results, not ground-truth scores.

**Code:** Loopcheck (see GitHub repo linked from the dataset page).
"""
    (out_dir / "README.md").write_text(card, encoding="utf-8")
    return len(flat)


# ---------------------------------------------------------------- main
def load_items(path):
    return [json.loads(line) for line in
            Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", default=str(ROOT / "data" / "loopcheck_v1.jsonl"))
    ap.add_argument("--out", default=str(ROOT / "report.md"))
    ap.add_argument("--export-hf", metavar="DIR",
                    help="also write a Hugging Face dataset folder to DIR")
    args = ap.parse_args()

    items = load_items(args.data)
    if args.export_hf:
        n = export_hf(items, args.export_hf)
        print(f"HF export: {n} rows -> {args.export_hf}/train.jsonl + README.md")

    judge, name = make_judge()
    result = evaluate(items, judge)
    result["judge"] = name
    result["mock"] = name.startswith("mock")
    charts_dir = Path(args.out).parent / "charts"
    write_charts(result, charts_dir)
    write_report(result, name, args.out, charts_dir.name)
    Path(args.out).with_suffix(".json").write_text(
        json.dumps(result, indent=2), encoding="utf-8")
    extra = ""
    if isinstance(judge, CachedJudge):
        extra = f" ({judge.calls} API calls, {judge.cache_hits} cache hits)"
    print(f"{result['items']} items, flip rate {result['flip_rate_pct']}%, "
          f"mean spread {result['mean_spread']} -> {args.out}{extra}")
    if result["mock"]:
        print("NOTE: mock judge — demo only, not real model results.")


if __name__ == "__main__":
    main()
