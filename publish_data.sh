#!/usr/bin/env bash
# Publie un export local (export_local.sh) sur GitHub, une branche par jeu : data-poe1, data-poe2.
# Un commit par ligue (version majeure.mineure du jeu : 3.30, 1.0…) : un nouvel export de la même
# ligue remplace son commit, une nouvelle ligue en ajoute un. Les fichiers sont minifiés (*.min.json
# publié sous le nom *.json, comme sur repoe-fork.github.io). Une étiquette <jeu>-<ligue> suit le
# dernier export de chaque ligue.
#
#   ./publish_data.sh [dossier de l'export] [poe1|poe2|all] [remote]
set -euo pipefail

SRC="$(realpath "${1:-../data}")"
WHICH="${2:-all}"
REMOTE="${3:-mine}"
REPO="$(cd "$(dirname "$0")" && pwd)"
WORKS=()
cleanup() {
  for w in "${WORKS[@]}"; do
    git -C "$REPO" worktree remove --force "$w" || rm -rf "$w"
  done
  git -C "$REPO" worktree prune
}
trap cleanup EXIT

publish() {
  local game="$1" dir="$SRC/$1" branch="data-$1"
  [[ -f "$dir/version.txt" ]] || { echo "$game : pas d'export dans $dir" >&2; return 1; }
  local version league
  version="$(tr -d '[:space:]' < "$dir/version.txt")"
  league="$(cut -d. -f1-2 <<< "$version")"
  local work
  work="$(mktemp -d)"
  WORKS+=("$work")

  git -C "$REPO" fetch -q "$REMOTE" "$branch" 2>/dev/null || true
  if git -C "$REPO" rev-parse -q --verify "refs/remotes/$REMOTE/$branch" >/dev/null; then
    git -C "$REPO" worktree add -q -B "$branch" "$work" "$REMOTE/$branch"
  else
    git -C "$REPO" worktree add -q --detach "$work"
    git -C "$work" checkout -q --orphan "$branch"
  fi
  git -C "$work" rm -rqf --ignore-unmatch . >/dev/null
  find "$work" -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +

  # fichiers minifiés sous leur nom normal ; un fichier sans version minifiée est copié tel quel
  for f in "$dir"/*.json; do
    case "$f" in *.min.json) continue ;; esac
    local name min
    name="$(basename "$f")"
    min="${f%.json}.min.json"
    if [[ -f "$min" ]]; then cp "$min" "$work/$name"; else cp "$f" "$work/$name"; fi
  done
  cp "$dir/version.txt" "$work/version.txt"
  # images propres au fork (portraits des PNJ)
  [[ -d "$dir/npc_portraits" ]] && cp -r "$dir/npc_portraits" "$work/npc_portraits"
  [[ -d "$dir/class_portraits" ]] && cp -r "$dir/class_portraits" "$work/class_portraits"
  printf '# RePoE %s\n\nExport %s (ligue %s) de notre fork de RePoE, lu par poe-tool.\n' \
    "$game" "$version" "$league" > "$work/README.md"
  # published.txt (date de publication) : repère d'un nouvel export, même à version égale ;
  # repris tel quel tant que le contenu ne change pas
  if git -C "$work" rev-parse -q --verify HEAD:published.txt >/dev/null; then
    git -C "$work" show HEAD:published.txt > "$work/published.txt"
  fi
  git -C "$work" add -A

  local last=""
  if git -C "$work" rev-parse -q --verify HEAD >/dev/null; then
    last="$(git -C "$work" log -1 --format=%s | sed -n 's/^.* ligue \([0-9.]*\) .*$/\1/p')"
  fi
  local msg="$game : ligue $league (version $version)"
  if git -C "$work" rev-parse -q --verify HEAD:published.txt >/dev/null && git -C "$work" diff --cached --quiet; then
    echo "$game : déjà publié ($version)"
    return 0
  fi
  date -u +%Y-%m-%dT%H:%M:%SZ > "$work/published.txt"
  git -C "$work" add published.txt
  if [[ -n "$last" && "$last" == "$league" ]]; then
    git -C "$work" commit -q --amend -m "$msg"
  else
    git -C "$work" commit -q -m "$msg"
  fi
  git -C "$work" tag -f "$game-$league" >/dev/null
  git -C "$work" push -q --force-with-lease "$REMOTE" "$branch"
  git -C "$work" push -q --force "$REMOTE" "refs/tags/$game-$league"
  echo "$game : publié $version sur $branch (étiquette $game-$league)"
}

case "$WHICH" in
  poe1 | poe2) publish "$WHICH" ;;
  all) publish poe1 && publish poe2 ;;
  *) echo "usage : $0 [dossier] [poe1|poe2|all] [remote]" >&2; exit 2 ;;
esac
