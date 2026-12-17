#!/usr/bin/env bash
# Start Ollama in Docker, pull the given models (with retries), and, when META is set, write a JSON
# description of the machine and the models there, for the evaluation report.
#
#   OLLAMA_IMAGE=ollama/ollama:0.40.23 META=results/meta.json .github/scripts/ollama.sh bge-m3 gpt-oss:20b
#
# One model is loaded at a time (OLLAMA_MAX_LOADED_MODELS=1): a 4-vCPU, 16 GB runner cannot hold a
# 13 GB language model and an embedding model together. A loaded model stays loaded until another
# one is needed.
set -euo pipefail

docker run -d --name ollama -p 11434:11434 \
  -e OLLAMA_CONTEXT_LENGTH=16384 \
  -e OLLAMA_KEEP_ALIVE=-1 \
  -e OLLAMA_MAX_LOADED_MODELS=1 \
  -e OLLAMA_NUM_PARALLEL=1 \
  "$OLLAMA_IMAGE" > /dev/null
for _ in $(seq 1 60); do curl -fs localhost:11434/api/version > /dev/null && break; sleep 1; done

for model in "$@"; do
  for attempt in 1 2 3 4 5; do
    if curl -fsS localhost:11434/api/pull -d "{\"model\": \"$model\", \"stream\": false}" > /dev/null; then
      echo "pulled $model"
      break
    fi
    if [ "$attempt" = 5 ]; then
      echo "could not pull $model" >&2
      exit 1
    fi
    sleep $((attempt * 15))
  done
done

if [ -n "${META:-}" ]; then
  mkdir -p "$(dirname "$META")"
  jq -n \
    --arg job "${JOB_LABEL:-}" \
    --arg cpu "$(lscpu | sed -n 's/^Model name: *//p' | head -1)" \
    --argjson cores "$(nproc)" \
    --argjson memory_gb "$(free -g | awk '/^Mem:/ {print $2}')" \
    --arg ollama "$(curl -fs localhost:11434/api/version | jq -r .version)" \
    --argjson models "$(curl -fs localhost:11434/api/tags | jq '[.models[] | {name, digest, size}]')" \
    '{job: $job, cpu: $cpu, cores: $cores, memory_gb: $memory_gb, ollama: $ollama, models: $models}' \
    > "$META"
  cat "$META"
fi
