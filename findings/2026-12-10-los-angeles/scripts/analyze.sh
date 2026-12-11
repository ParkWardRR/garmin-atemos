#!/bin/bash
# Run the band-aware listener and the energy survey over one capture.
# Usage: analyze.sh <file> <band> <center-hz> [phy]
set -u
P="$HOME/.venv-atemos/bin/python"
CODE="$HOME/atemos-code"
OUT="$HOME/atemos-hunt/results"
F="$(readlink -f "${1:?file}")"
BAND="${2:?band}"
C="${3:?center hz}"
PHY="${4:-}"
TAG="$(basename "$F" .cu8)${PHY:+-$PHY}"
mkdir -p "$OUT"
cd "$CODE" || exit 1
ARGS=(--band "$BAND" --center-hz "$C" --sample-rate 250000 --stats)
if [ -n "$PHY" ]; then ARGS+=(--phy "$PHY"); fi
"$P" -m atemos listen "$F" "${ARGS[@]}" >"$OUT/$TAG.frames.jsonl" 2>"$OUT/$TAG.stats.txt"
if [ -z "$PHY" ]; then
  "$P" tools/channel_survey.py "$F" --band "$BAND" --center-hz "$C" >"$OUT/$TAG.survey.json" 2>&1
fi
read -r FRAMES _ <<<"$(wc -l <"$OUT/$TAG.frames.jsonl")"
pick() { grep -o "\"$1\": [0-9.]*" "$OUT/$TAG.stats.txt" | tail -1 | tr -d ' ' | cut -d: -f2; }
echo "$TAG frames=$FRAMES windows=$(pick windows) preamble_candidates=$(pick preamble_candidates) checksum_rejected=$(pick checksum_rejected) ambiguous=$(pick ambiguous_bursts) seconds=$(pick processing_seconds)"
