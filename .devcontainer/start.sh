#!/usr/bin/env bash
set -eu
repo=${GITHUB_REPOSITORY:-$(gh repo view --json nameWithOwner --jq .nameWithOwner)}
run=$(gh api "repos/$repo/actions/workflows/lyra.yml/runs?branch=main&status=success&per_page=1" --jq '.workflow_runs[0].id')
cache="$HOME/.cache/lyra/$run"
model_dir=("$cache"/lyra-v1-*/model)
if [[ ! -f "${model_dir[0]}/model.safetensors" ]]; then
  mkdir -p "$cache"
  gh run download "$run" --repo "$repo" --pattern 'lyra-v1-*' --dir "$cache"
  model_dir=("$cache"/lyra-v1-*/model)
fi
if [[ ! -f "${model_dir[0]}/model.safetensors" ]]; then
  echo "No trained model found for run $run." >&2
  exit 1
fi
if curl -sS --max-time 2 http://127.0.0.1:8000/ready >/dev/null 2>&1; then
  exit 0
fi
OMP_NUM_THREADS=2 nohup python chat.py "${model_dir[0]}" > "$cache/chat.log" 2>&1 </dev/null &

# Only a Codespace explicitly designated by its owner may serve public chat.
if [[ -n "${CODESPACE_NAME:-}" && -f "$HOME/.cache/lyra/public-$CODESPACE_NAME" ]]; then
  for attempt in {1..30}; do
    if curl -sS --max-time 2 http://127.0.0.1:8000/ready >/dev/null 2>&1 &&
       gh codespace ports visibility 8000:public -c "$CODESPACE_NAME"; then
      exit 0
    fi
    sleep 2
  done
  echo "Could not restore public access to Lyra." >&2
  exit 1
fi
