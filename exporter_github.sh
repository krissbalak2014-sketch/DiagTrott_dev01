#!/usr/bin/env bash
# Usage : ./exporter_github.sh https://github.com/<utilisateur>/diagtrott.git
set -e
if [ -z "$1" ]; then
  echo "Usage : $0 <url-du-depot-github>"
  exit 1
fi
cd "$(dirname "$0")"
git remote remove origin 2>/dev/null || true
git remote add origin "$1"
git branch -M main
git push -u origin main
echo "Export GitHub terminé."
