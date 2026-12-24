# Wolfeus LakeHouse AI

## Jarvis v1

Jarvis summarizes a software issue and suggests one next step. The [GitHub Actions workflow](../../actions/workflows/jarvis.yml) trains on 30 synthetic examples and compares the result with [SmolLM2-135M-Instruct](https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct) on six separate issues. The base model uses Apache 2.0. Jarvis changes its weights through three epochs of supervised fine-tuning.

Run **Jarvis v1** from Actions to train on a GitHub-hosted CPU. Optionally enter an issue in the workflow form. The artifact contains the model, tokenizer, and evaluation.json with both sets of responses, reference answers, format scores, and any custom response. Artifacts expire after 14 days. Each run uses private repository Actions minutes.

For a downstream GitHub Actions job, check out this repository at the artifact's commit and install the package with `python -m pip install .`. Extract the artifact into `output/` and use the Python interface.

```python
from jarvis import Jarvis

assistant = Jarvis("output/model")
print(assistant.summarize("The dashboard freezes when a report has no rows."))
```

The same interface is available through `jarvis output/model "The dashboard freezes when a report has no rows."`. Review generated suggestions before acting on them.

## Roadmap

- v2 Lyra (Literally Your Responsive Assistant)
- v3 REED (Really Everything Except Dumb)
