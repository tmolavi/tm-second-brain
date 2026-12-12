#!/usr/bin/env bash
set -euo pipefail
set -a
source /opt/projects/turkey-automation/.gateway_env
set +a
export HERMES_HOME=/opt/projects/hamzad-hermes-dashboard/data
export DOSSIERS_DIR=/opt/projects/tm-second-brain-vaults/project_dossiers
export SKILLS_ROOT=/opt/projects/hamzad-hermes-dashboard/data/skills
export LOCAL_ROUTER_URL=http://127.0.0.1:8080/v1
export LOCAL_ROUTER_API_KEY="$HAMZAD_GATEWAY_KEY"
export POOYA_SKIP_SCP=1
exec /opt/projects/turkey-automation/.venv/bin/python /opt/projects/turkey-automation/council/pooya_surplus_council.py "$@"
