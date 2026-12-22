#!/usr/bin/env bash
# Install the 3D craft skills: ./install.sh [--target all|agents|claude|codex|opencode|pi]
set -euo pipefail

target=all
while [ $# -gt 0 ]; do
  case $1 in
    --target) target=${2:-}; shift; [ $# -eq 0 ] || shift ;;
    --target=*) target=${1#*=}; shift ;;
    *) target="$1"; shift ;;
  esac
done

case $target in
  agents|codex|opencode|pi) roots=(.agents) ;; # Codex, OpenCode, Pi and Antigravity all read ~/.agents/skills
  claude) roots=(.claude) ;;
  all) roots=(.agents .claude) ;;
  *) echo "Unknown target '$target'. Use all, agents, claude, codex, opencode or pi." >&2; exit 2 ;;
esac

src=
if [ -f "${BASH_SOURCE[0]:-}" ]; then src="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/skills"; fi
if [ ! -d "$src" ]; then # piped from curl
  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT
  curl -fsSL https://github.com/giBiLatoR/3d-craft-skills/archive/refs/heads/main.tar.gz | tar -xz -C "$tmp"
  src="$tmp/3d-craft-skills-main/skills"
fi

python=python
command -v python >/dev/null 2>&1 || python=python3

for root in "${roots[@]}"; do
  dest="$HOME/$root/skills"
  mkdir -p "$dest"
  cp -R "$src/." "$dest/"
  for skill in threejs-craft sculta-craft blender-craft; do # point commands at this install
    sed -e "s|\$HOME/.agents/skills|\$HOME/$root/skills|g" -e "s|python \"\\\$HOME|$python \"\$HOME|g" "$src/$skill/SKILL.md" > "$dest/$skill/SKILL.md"
  done
  echo "Installed threejs-craft, sculta-craft and blender-craft in $dest"
done
