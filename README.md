# Wolfeus LakeHouse AI

**Free to use · Proprietary software.** You may use the app and its authorized releases at no charge. All rights to the original code and project materials are reserved. See the [license](LICENSE).

Lyra (Literally Your Responsive Assistant) was developed by Anurag Mishra [Wolfeus] at Wolfeus LakeHouse.

## Chat with Lyra

[Create a GitHub Codespace](https://github.com/codespaces/new?repo=1510683407) on main. The setup downloads the latest trained Lyra v1 model from Actions and opens the chat on private port 8000. If the tab does not open, select **Ports**, then open **Lyra chat**. Stop the Codespace when finished to limit compute usage.

The chat uses up to five previous exchanges. Factual questions trigger a search before generation. The chat sends the current query to Wikipedia by default, or to Brave Search when the Codespace has a BRAVE_SEARCH_API_KEY secret. Turn off search for private topics. Expand Sources searched to inspect the excerpts. A notice appears if retrieval fails. Reloading the page clears the conversation. Lyra can make mistakes even when results are available. The training report compares eight unseen follow-ups before and after dialogue training. If the artifact has expired, run **Lyra v1** on main and restart the Codespace.

Lyra calculates basic arithmetic locally before web search or model generation. Try “What is ten times ten?”, “15 percent of 200” or “(3 + 4) × 2”.

## Voice and camera

- **AudioScope**. Type a question or select Speak and allow microphone access. A completed spoken question is sent automatically. The browser may use a remote recognition service.
- **Spectroscope**. Lyra speaks each reply using Emma by default. The current word appears during playback. Enable Keep captions to build and retain the full reply as she speaks. Replay repeats a reply. Stop speech interrupts it. Browser voice is an alternative and depends on browser word events for captions.
- **Fieldscope**. Ask “What can you see?” and approve a single scan. Lyra describes the detected objects, then the camera closes. Ask “Show me what you see” for a live preview, which stays open until you close it or ask another question. Camera frames stay in the browser. Questions with a scan bypass external search and send only object labels and positions alongside the message.

The chat loads Fieldscope’s [published detector](https://wolfeusmishra.github.io/Fieldscope/detector.js) when a camera request is approved. It recognizes 80 object classes. It can count detected people and objects, but it cannot read text or identify individuals.

Codespaces installs Kokoro 0.9.4 for Emma, Heart and Bella. On an existing installation, run `python -m pip install kokoro==0.9.4` in the chat environment and restart the server. The first spoken reply downloads Kokoro's model and voice files on the server. The browser receives the generated audio and word timings.

The integrations run in the chat served by `python chat.py <model-directory>` or a Codespace created from the updated main branch. The standalone projects are [AudioScope](https://github.com/WolfeusMishra/AudioScope), [Spectroscope](https://github.com/WolfeusMishra/Spectroscope) and [Fieldscope](https://github.com/WolfeusMishra/Fieldscope).

## Next Lyra upgrade checklist

**First experiment.** Use [Vanilla run 2](../../actions/runs/51846343362) as the baseline. Its artifact expires on 8 January 2027. Keep the checkpoint in private GitHub storage before expiry. The default training script starts from SmolLM2, so explicitly load the saved model for this experiment.

- Run one isolated GitHub Actions comparison with a 20-minute timeout. Use one pass over up to 120 short examples from [OpenAssistant](https://huggingface.co/datasets/OpenAssistant/oasst1), [Smol-Constraints](https://huggingface.co/datasets/HuggingFaceTB/smoltalk) and [Glaive RAG](https://huggingface.co/datasets/glaiveai/RAG-v1). Record dataset revisions and example IDs. Keep the existing context checks and both questions below for evaluation.
- Compare the actual answers before and after training. Check for repeated steps, incomplete endings, missing concepts and incorrect citations. Use fixed passages for the first retrieval tests to avoid spending search credits. Review the results before deploying or expanding the sample.
- Test [Tavily basic search](https://docs.tavily.com/documentation/api-credits) separately with a server-side key and a shared usage cap. Keep Wikipedia available when the allowance runs out.


Use the current trained Vanilla checkpoint as the starting point. Record its GitHub Actions run ID and compare the upgraded model against it on the same held-out questions. Keep the following two-turn conversation out of the training set.

1. “What are the steps involved in development of a software?”
2. “i want to understand the steps involved in development of an AI model”

- [ ] **Software development.** Explain the lifecycle from requirements through design, implementation, testing, deployment and maintenance. Reject filler such as “Test the testing” and duplicate deployment steps.
- [ ] **AI development.** Cover the objective, data preparation, training and validation splits, model choice, tuning, held-out evaluation, deployment and monitoring. Explain the retraining loop once, including when to stop.
- [ ] **Repetition and endings.** Test for repeated blocks like steps 5–9, 10–14 and 15–19 in the original AI answer. Check whether generation reached the 160-token limit. Require a complete final sentence and no dangling number such as “20.” or “Test the optimization 2”.
- [ ] **Presentation and evidence.** Render each numbered step on its own line. Distinguish search results from sources supporting specific claims. Test with search enabled and disabled.
- [ ] **Training.** Fine-tune the existing checkpoint on reviewed examples of concise, accurate answers and follow-ups. Compare completeness, repetition, truncation and factual accuracy with Vanilla. Retain the existing identity and context tests.
- [ ] **Volunteer feedback.** Before collecting examples, offer a separate opt-in with a clear explanation of training use. Let participants review what they share. Remove personal details, review corrections and keep approved examples in restricted storage. Ordinary chat is temporary and does not train the model.

## Brave Search

Create a [Brave Search API key](https://api-dashboard.search.brave.com/documentation/quickstart). In [Codespaces secrets](https://github.com/settings/codespaces), add it as BRAVE_SEARCH_API_KEY and grant access to Wolfeus-LakeHouse-AI. Stop and restart the Codespace. The chat footer should show **Use Brave Search for factual questions**. Each search sends the current query to Brave and retrieves up to three web snippets.

## Test Lyra on GitHub

1. Open [Test Lyra](../../actions/workflows/test-lyra.yml) and select **Run workflow** on main.
2. Enter a software issue and start the run. Leave the training run ID blank to use the latest successful run on main.
3. Open the completed run’s **Summary** to see your issue, Lyra’s response and the training run that supplied the model.

Each test uses a GitHub-hosted runner and the saved model. If the weights have expired, run [Lyra v1](../../actions/workflows/lyra.yml) on main to refresh them.

## Lyra

**Version** Generation 4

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
