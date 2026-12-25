import os
from html import escape
from pathlib import Path

from lyra import Lyra


def main():
    issue = os.environ["ISSUE"].strip()
    if not issue:
        raise SystemExit("Enter a software issue.")
    answer = Lyra("output/model").summarize(issue)
    if not answer:
        raise SystemExit("Lyra returned an empty response.")

    run = os.environ["TRAINING_RUN"]
    source = f'{os.environ["GITHUB_SERVER_URL"]}/{os.environ["GITHUB_REPOSITORY"]}/actions/runs/{run}'
    report = f"""## Lyra v1

### Your issue

<pre>{escape(issue)}</pre>

### Lyra’s response

<pre>{escape(answer)}</pre>

[Training run {run}]({source}) · Review the suggestion before acting on it.
"""
    Path(os.environ["GITHUB_STEP_SUMMARY"]).write_text(report, encoding="utf-8")
    if os.environ["GITHUB_EVENT_NAME"] == "push":
        print(answer)


if __name__ == "__main__":
    main()
