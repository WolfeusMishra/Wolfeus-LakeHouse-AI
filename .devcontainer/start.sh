#!/usr/bin/env bash
set -eu
repo=$(gh repo view --json nameWithOwner --jq .nameWithOwner)
run=$(gh api "repos/$repo/actions/workflows/lyra.yml/runs?branch=main&status=success&per_page=1" --jq '.workflow_runs[0].id')
cache="$HOME/.cache/lyra/$run"
if [[ ! -f "$cache/model/model.safetensors" ]]; then
  mkdir -p "$cache"
  gh run download "$run" --repo "$repo" --pattern 'lyra-v1-*' --dir "$cache"
fi
OMP_NUM_THREADS=2 nohup python chat.py "$cache/model" > "$cache/chat.log" 2>&1 </dev/null &
