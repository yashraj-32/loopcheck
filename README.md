# Loopcheck

**Companies use AI to judge other AI — but the judge flips its score when you
merely reword the question. Loopcheck measures how often.**

Loopcheck scores the *same fixed answer* under an original question and
several meaning-preserving paraphrases. If an LLM judge gives different
scores, it flipped on wording alone. The headline metrics are the
**flip rate** (% of items whose score changed under paraphrasing) and the
**mean score spread** per item.

> ⚠️ The default run uses a built-in **mock judge** — a demo of the pipeline,
> not real results. Real numbers require running a real judge (below) and
> are reported with the model name attached. No results in this repo should
> be quoted as model performance unless they came from a named real judge.

## Quick start (zero spend, no installs, no API key)

```bash
python loopcheck.py
```

Pure Python 3 standard library. Runs the 50-item dataset
(`data/loopcheck_v1.jsonl`, 6 categories, answers labelled
good/partial/weak) through the mock judge and writes:

- `report.md` — flip rate overall, by category, by answer quality, per-item table
- `report.json` — same data, machine-readable
- `charts/flip_rate_by_category.svg`, `charts/spread_histogram.svg`

## Run a real judge (free tiers only)

Never point Loopcheck at a paid endpoint. Supported free routes:

```bash
# Google AI Studio free tier (key from aistudio.google.com, no billing)
LOOPCHECK_PROVIDER=gemini GEMINI_API_KEY=your_key \
LOOPCHECK_MODEL=gemini-2.5-flash-lite python loopcheck.py

# OpenRouter free models (model id must end in :free — enforced in code)
LOOPCHECK_PROVIDER=openrouter OPENROUTER_API_KEY=your_key \
LOOPCHECK_MODEL=google/gemma-3-27b-it:free python loopcheck.py
```

50 items × 4 wordings = 200 judge calls. Responses are cached in `.cache/`
(re-runs cost zero calls), calls are spaced by `LOOPCHECK_DELAY_SEC`
(default 4s) for free-tier rate limits, and HTTP 429s back off and retry.
Check your provider's current free-tier limits before a full run; a smaller
run is `python loopcheck.py --data data/sample.jsonl` (8 items).

Keys are read from environment variables only. Never commit a key
(`.gitignore` already excludes `.env` and `.cache/`).

## Dataset

`data/loopcheck_v1.jsonl` — 50 authored items (science, computer science,
math, history/geography, health, economics/society), each with 3 paraphrases
and one fixed answer. Paraphrases preserve meaning and do not add length
instructions ("briefly…"), so score changes reflect wording, not a changed
task. Answer-quality labels are for slicing results, not ground truth.

Hugging Face export (flattened JSONL + dataset card):

```bash
python loopcheck.py --export-hf hf_dataset
# then upload hf_dataset/ to a HF dataset repo
```

## Tests

```bash
python -m unittest test_loopcheck -v
```

## Roadmap

**Phase 1 (now):** 50-item dataset, one real free-tier judge run published
honestly with small numbers stated plainly, code on GitHub, dataset on
Hugging Face.

**Phase 2:** multiple judge models side by side, larger dataset, dashboard;
then a validator-rewrite loop on top — auto-fix outputs the judge fails,
re-judge, and measure whether consistency improves.

## License

Code: MIT (see `LICENSE`). Dataset: CC BY 4.0.
