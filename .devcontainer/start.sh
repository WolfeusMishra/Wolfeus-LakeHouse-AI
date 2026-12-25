#!/usr/bin/env bash
set -eu
repo=$(gh repo view --json nameWithOwner --jq .nameWithOwner)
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
OMP_NUM_THREADS=2 nohup python chat.py "${model_dir[0]}" > "$cache/chat.log" 2>&1 </dev/null &
