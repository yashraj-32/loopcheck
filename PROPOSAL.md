# Loopcheck proposal

Applicant: Yash Raj — yashrajsharma332@gmail.com — +91-8360078654
GitHub: https://github.com/yashraj-32/loopcheck
LinkedIn: https://www.linkedin.com/in/yashraj-0p
Hugging Face: https://huggingface.co/letitbeop

My name is Yash Raj, and I am a third year BTech student at Lovely Professional University in Phagwara. I am set to graduate in 2029. At present, my CGPA is 8.18. I created Loopcheck, an open-source Python tool that helps identify LLM agents that become stuck repeating the same tool calls. The tool monitors the sequence of calls and results to identify recurring patterns, allowing it to halt a run before additional tokens and time are wasted. During my latest test set evaluation, Loopcheck successfully identified all 23 tasks that were stuck across 12 different task families, achieving this with zero false alarms during 20 healthy runs and a mean catch time of 6.8 calls. The code is available publicly under the MIT license, and the trajectories are openly shared on Hugging Face. I am seeking support to enhance the benchmark, evaluate more agent frameworks, cover the costs of model API runs, and openly publish the results. The funding would be allocated to compute, API credits, human review of trajectories, and the time needed to maintain the open-source release. This is significant because a stuck agent silently depletes resources, and a straightforward detector that anyone can operate is more trustworthy than a closed dashboard. I plan to share the code, data, and any negative results publicly, allowing other developers to verify the work and utilize it.

## Plan
- Month 1: larger task set, more frameworks, human-labelled trajectories
- Month 2: model runs, simple rules vs learned detectors, false-alarm testing
- Month 3: public release, documentation, tests, write-up with negative results

## Budget use
- Compute and model API runs
- Human review of trajectories
- Open-source maintenance, tests, examples, documentation

## Risks
- Simple repetition rules failing on messier real-world agents
- False alarms on healthy long-running tasks
- Small initial test set

AI disclosure: AI assistance used for drafting and editing
