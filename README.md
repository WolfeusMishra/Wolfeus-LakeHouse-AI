# Wolfeus LakeHouse AI

**Free to use · Proprietary software.** You may use the app and its authorized releases at no charge. All rights to the original code and project materials are reserved. See the [license](LICENSE).

Lyra (Literally Your Responsive Assistant) was developed by Anurag Mishra [Wolfeus] at Wolfeus LakeHouse.

## Chat with Lyra

[Create a GitHub Codespace](https://github.com/codespaces/new?repo=1510683407) on main. The setup downloads the latest trained Lyra v1 model from Actions and opens the chat on private port 8000. If the tab does not open, select **Ports**, then open **Lyra chat**. Stop the Codespace when finished to limit compute usage.

The chat uses up to five previous exchanges. Factual questions trigger a search before generation. The chat sends the current query to Wikipedia by default, or to Brave Search when the Codespace has a BRAVE_SEARCH_API_KEY secret. Turn off search for private topics. Expand Sources searched to inspect the excerpts. A notice appears if retrieval fails. Reloading the page clears the conversation. Lyra can make mistakes even when results are available. The training report compares eight unseen follow-ups before and after dialogue training. If the artifact has expired, run **Lyra v1** on main and restart the Codespace.

## Brave Search

Create a [Brave Search API key](https://api-dashboard.search.brave.com/documentation/quickstart). In [Codespaces secrets](https://github.com/settings/codespaces), add it as BRAVE_SEARCH_API_KEY and grant access to Wolfeus-LakeHouse-AI. Stop and restart the Codespace. The chat footer should show **Use Brave Search for factual questions**. Each search sends the current query to Brave and retrieves up to three web snippets.

## Test Lyra on GitHub

1. Open [Test Lyra](../../actions/workflows/test-lyra.yml) and select **Run workflow** on main.
2. Enter a software issue and start the run. Leave the training run ID blank to use the latest successful run on main.
3. Open the completed run’s **Summary** to see your issue, Lyra’s response and the training run that supplied the model.

Each test uses a GitHub-hosted runner and the saved model. If the weights have expired, run [Lyra v1](../../actions/workflows/lyra.yml) on main to refresh them.

## Lyra

**Version** Vanilla (v1)

Lyra summarizes a software issue and suggests one next step. The [GitHub Actions workflow](../../actions/workflows/lyra.yml) trains on 30 synthetic examples and compares the result with [SmolLM2-135M-Instruct](https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct) on six separate issues. The base model uses Apache 2.0. Lyra changes its weights through three epochs of supervised fine-tuning.

Changes to the model, training data, package or workflow on main trigger training. Run **Lyra v1** from Actions to train on a GitHub-hosted CPU. Optionally enter an issue in the workflow form. The artifact contains the model, tokenizer, and evaluation.json with both sets of responses, reference answers, format scores, and any custom response. Artifacts expire after 14 days. Each run uses private repository Actions minutes.

For a downstream GitHub Actions job, check out this repository at the artifact's commit and install the package with `python -m pip install .`. Extract the artifact into `output/` and use the Python interface.

```python
from lyra import Lyra

assistant = Lyra("output/model")
print(assistant.summarize("The dashboard freezes when a report has no rows."))
```

The same interface is available through `lyra output/model "The dashboard freezes when a report has no rows."`. Review generated suggestions before acting on them.

## Roadmap

- v1 Lyra (Literally Your Responsive Assistant)
- v2 Reed (Really Everything Except Dumb)
