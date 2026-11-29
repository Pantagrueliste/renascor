#!/bin/bash
# Incremental duplicate pass on Hypatia for the corpus rows restored from backups (29 Nov 2026).
#   sbatch --output=$HOME/renascor-dedup/logs/%x-%j.out harvest/slurm/dedup_incremental.sbatch   (run from ~/renascor-dedup/Renascor)
# Inputs in ~/renascor-dedup/work: index.sqlite (fingerprint index of snapshot v2026.11d), snap11e.sqlite,
# restored_pollux.jsonl and restored_complement.jsonl (staging records of the restored rows).
# Outputs: new_docs.json, cross_dedup_incr.json, resolved_incr.json (the texts to mark is_dup in v2026.11f).
#SBATCH --job-name=renascor-dedup
#SBATCH --partition=large-short
#SBATCH --cpus-per-task=16
#SBATCH --mem=48G
#SBATCH --time=08:00:00
set -euo pipefail
W="$HOME/renascor-dedup/work"
export RQ_ROOT="$HOME/renascor-dedup/RQ" RQ_WORKERS="${SLURM_CPUS_PER_TASK:-16}"
cd "$HOME/renascor-dedup/Renascor"
python3 harvest/add_restored_docs.py "$W/index.sqlite" "$W/new_docs.json" "$W/restored_pollux.jsonl" "$W/restored_complement.jsonl"
RQ_ONLY_DOCS="$W/new_docs.json" python3 harvest/cross_dedup.py "$W/index.sqlite" "$W/snap11e.sqlite" "$W/cross_dedup_incr.json"
python3 harvest/resolve_dups.py "$W/cross_dedup_incr.json" harvest/dedup_policy_2026-11-29.json "$W/resolved_incr.json" "$W/index.sqlite"
echo done
