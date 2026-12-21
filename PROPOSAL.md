# Loopcheck proposal

Applicant: Yash Raj — yashrajsharma332@gmail.com — +91-8360078654
GitHub: https://github.com/yashraj-32/loopcheck
LinkedIn: https://www.linkedin.com/in/yashraj-0p
Hugging Face: https://huggingface.co/letitbeop

My name is Yash Raj, and I am a BTech student in my 3rd semester at Lovely Professional University in Phagwara. I am set to graduate in 2029. At present, my CGPA is 8.18. I created Loopcheck, an open-source Python tool that measures how often an LLM judge changes its score when the same fixed answer is scored under an original question and meaning-preserving paraphrases of that question. It reports the flip rate (the share of items whose score changed under paraphrasing) and the mean score spread per item. In a preliminary manual run with a Gemini Plus judge on 18-19 December 2026, 4 of 15 items flipped (~27%) on rewording alone. That is a small, preliminary sample from a single judge, not a general estimate; the per-item scores and method are published in [results-gemini-plus-2026-12-18.md](results-gemini-plus-2026-12-18.md). The code is available publicly under the MIT license. I am seeking support to expand the item set, evaluate more judge models side by side, cover the costs of model runs, and openly publish the results, including negative ones. This matters because LLM judges are used to evaluate other AI systems, and a judge whose score flips on rewording alone can make those evaluations unreliable; a small open tool lets anyone check this for themselves instead of trusting a closed dashboard.

## Plan
- Month 1: larger item set with reviewed paraphrases, more judge models
- Month 2: repeated judge runs, flip-rate and score-spread analysis by category and answer quality
- Month 3: public release, documentation, tests, write-up with negative results

## Budget use
- Compute and model API runs
- Human review of items and paraphrases
- Open-source maintenance, tests, examples, documentation

## Risks
- Paraphrases that unintentionally change meaning
- Judge non-determinism confounding the flip rate
- Small initial sample (15 items, one judge so far)

AI disclosure: AI assistance used for drafting and editing
