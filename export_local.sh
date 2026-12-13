#!/usr/bin/env bash
# Export local des données utilisées par poe-tool, pour PoE1 et PoE2.
#   ./export_local.sh [dossier de sortie] [poe1|poe2|all]
# Le dossier reçoit poe1/ et poe2/ ; version.txt est écrit en dernier (l'appli réimporte quand il change).
# CDN1 / CDN2 : adresse du serveur de mise à jour à utiliser (sinon demandée à ggpk.exposed).
set -euo pipefail
cd "$(dirname "$0")"
OUT="$(realpath -m "${1:-../data}")"
WHICH="${2:-all}"
PY="${PYTHON:-../.venv/bin/repoe}"
# les images restent prises sur repoe-fork.github.io
export REPOE_NO_IMAGES="${REPOE_NO_IMAGES-1}"

POE1_MODULES=(base_items mods uniques gems essences fossils world_areas quests npcs bosses monsters)
POE2_MODULES=(base_items mods uniques skill_gems skills augments world_areas keywords quests npcs bosses monsters)

cdn_url() {
  local n=$1 url
  for _ in 1 2 3 4 5; do
    url=$(curl -fsS "https://ggpk.exposed/version?poe=$n&live" 2>/dev/null || true)
    if [[ $url == https://*poecdn.com/* ]]; then echo "$url"; return; fi
    sleep 5
  done
  echo "impossible d'obtenir l'adresse du serveur de mise à jour (PoE$n) ; définir CDN$n" >&2
  exit 1
}

run() {
  local game=$1 n=$2; shift 2
  local var="CDN$n" url
  url="${!var:-$(cdn_url "$n")}"
  local version; version=$(basename "$url")
  local dir="$OUT/$game" tmp="$OUT/.$game.tmp"
  echo "== $game $version → $dir"
  rm -rf "$tmp"; mkdir -p "$tmp"
  local flag=(); [[ $n == 2 ]] && flag=(-2)
  "$PY" "$@" "${flag[@]}" -f "$url" -o "$tmp/"
  echo "$version" > "$tmp/version.txt"
  # remplace l'export précédent d'un coup (version.txt compris)
  rm -rf "$dir.old"; [[ -d $dir ]] && mv "$dir" "$dir.old"
  mv "$tmp" "$dir"; rm -rf "$dir.old"
}

mkdir -p "$OUT"
[[ $WHICH == all || $WHICH == poe1 ]] && run poe1 1 "${POE1_MODULES[@]}"
[[ $WHICH == all || $WHICH == poe2 ]] && run poe2 2 "${POE2_MODULES[@]}"
echo "terminé : $OUT"
