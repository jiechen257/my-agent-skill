#!/usr/bin/env bash
set -euo pipefail

# install.sh — Bootstrap skills for Claude Code, Codex, and Antigravity
# Usage: git clone <repo> && cd my-agent-skill && ./install.sh
#
# Behavior:
#   - Creates symlinks in ~/.claude/skills/ and ~/.codex/skills/ for each skill
#   - Installs active skills from registry/skills.yaml
#   - Skips vendored source snapshots that are marked codex=false and claude=false
#   - Optional: EXTRA_SKILL_ROOTS=/path/to/skills[:/path/to/other/skills] ./install.sh
#   - Idempotent: safe to run multiple times
#   - Skips: pithos-* (managed by Pithos), dogfooding (device-specific)
#   - Syncs ~/.agents/skills/ to ~/.gemini/config/skills/ if Antigravity is configured
#   - Use --antigravity-only to sync only the shared skills

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS_SRC="$SCRIPT_DIR/skills"
REGISTRY="$SCRIPT_DIR/registry/skills.yaml"

CLAUDE_DST="$HOME/.claude/skills"
CODEX_DST="$HOME/.codex/skills"
AGENTS_SRC="$HOME/.agents/skills"
ANTIGRAVITY_CONFIG="$HOME/.gemini/config"

sync_antigravity_skills() {
  local dest="$ANTIGRAVITY_CONFIG/skills"
  local skill_dir target

  if [ ! -d "$AGENTS_SRC" ]; then
    echo "  SKIP [antigravity]: source directory not found: $AGENTS_SRC"
    return
  fi

  mkdir -p "$dest"
  for skill_dir in "$AGENTS_SRC"/*; do
    [ -f "$skill_dir/SKILL.md" ] || continue
    target="$dest/${skill_dir##*/}"
    if [ -L "$target" ] && [ "$(readlink "$target")" = "$skill_dir" ]; then
      continue
    fi
    if [ -e "$target" ] || [ -L "$target" ]; then
      echo "  WARN [antigravity]: ${skill_dir##*/} already exists, skipping"
      continue
    fi
    ln -s "$skill_dir" "$target"
    echo "  LINK [antigravity]: ${skill_dir##*/} → $skill_dir"
  done

  for target in "$dest"/*; do
    [ -L "$target" ] || continue
    skill_dir="$AGENTS_SRC/${target##*/}"
    if [ "$(readlink "$target")" = "$skill_dir" ] && [ ! -f "$skill_dir/SKILL.md" ]; then
      rm "$target"
      echo "  REMOVE [antigravity]: ${target##*/} → $skill_dir"
    fi
  done
}

case "${1:-}" in
  --antigravity-only)
    sync_antigravity_skills
    exit 0
    ;;
esac

SKIP_PATTERNS=("pithos-" "dogfooding")

should_skip() {
  local name="$1"
  for pattern in "${SKIP_PATTERNS[@]}"; do
    if [[ "$name" == ${pattern}* ]]; then
      return 0
    fi
  done
  return 1
}

link_skill() {
  local skill_dir="$1"
  local skill_name="$2"
  local dest_root="$3"
  local label="$4"

  local target="$dest_root/$skill_name"

  if [ -L "$target" ]; then
    local current
    current="$(readlink "$target")"
    if [ "$current" = "$skill_dir" ] || [ "$current" = "${skill_dir%/}" ]; then
      return 1  # already correct
    else
      echo "  UPDATE [$label]: $skill_name (was → $current)"
      rm "$target"
    fi
  elif [ -e "$target" ]; then
    echo "  WARN [$label]: $skill_name exists as regular directory, skipping"
    return 2
  fi

  ln -s "${skill_dir%/}" "$target"
  echo "  LINK [$label]: $skill_name → ${skill_dir%/}"
  return 0
}

skill_roots=("$SKILLS_SRC")
if [ -n "${EXTRA_SKILL_ROOTS:-}" ]; then
  IFS=':' read -r -a extra_roots <<< "$EXTRA_SKILL_ROOTS"
  for extra_root in "${extra_roots[@]}"; do
    [ -n "$extra_root" ] || continue
    skill_roots+=("$extra_root")
  done
fi

echo "Installing skills from:"
for skill_root in "${skill_roots[@]}"; do
  echo "  $skill_root"
done
echo ""

# Ensure target directories exist
mkdir -p "$CLAUDE_DST"
targets=("$CLAUDE_DST|claude")
if [ -d "$HOME/.codex" ]; then
  mkdir -p "$CODEX_DST"
  targets+=("$CODEX_DST|codex")
fi

installed=0
skipped=0
removed=0
active_skill_dirs=()

list_registry_skills() {
  awk '
    function emit() {
      if (name != "") {
        print name "|" path "|" codex "|" claude
      }
    }
    /^[[:space:]]*-[[:space:]]name:/ {
      emit()
      name=$3
      path=codex=claude=""
      next
    }
    /^[[:space:]]*path:/ { path=$2; next }
    /^[[:space:]]*codex:/ { codex=$2; next }
    /^[[:space:]]*claude:/ { claude=$2; next }
    END { emit() }
  ' "$REGISTRY"
}

remember_active_dir() {
  active_skill_dirs+=("${1%/}")
}

is_active_dir() {
  local target="${1%/}"
  local active
  for active in "${active_skill_dirs[@]}"; do
    [ "$target" = "$active" ] && return 0
  done
  return 1
}

install_registry() {
  local name path codex claude skill_dir

  while IFS='|' read -r name path codex claude; do
    [ -n "$name" ] || continue
    skill_dir="$SCRIPT_DIR/$path"

    if [ "$codex" != "true" ] && [ "$claude" != "true" ]; then
      echo "  SKIP: $name (disabled or sync source only)"
      ((skipped+=1))
      continue
    fi

    if [ ! -e "$skill_dir/SKILL.md" ]; then
      echo "  SKIP: $name (sync source, no SKILL.md)"
      ((skipped+=1))
      continue
    fi

    if should_skip "$name"; then
      echo "  SKIP: $name (excluded pattern)"
      ((skipped+=1))
      continue
    fi

    remember_active_dir "$skill_dir"

    for entry in "${targets[@]}"; do
      dest_root="${entry%%|*}"
      label="${entry##*|}"
      case "$label" in
        codex) [ "$codex" = "true" ] || continue ;;
        claude) [ "$claude" = "true" ] || continue ;;
      esac
      link_skill "$skill_dir" "$name" "$dest_root" "$label" && ((installed+=1)) || true
    done
  done < <(list_registry_skills)
}

install_from_root() {
  local root="$1"

  if [ ! -d "$root" ]; then
    echo "  WARN: skill root not found, skipping: $root"
    return
  fi

  while IFS= read -r -d '' skill_file; do
    local skill_dir
    local skill_name
    skill_dir="$(dirname "$skill_file")"
    skill_name="$(basename "$skill_dir")"

    if should_skip "$skill_name"; then
      echo "  SKIP: $skill_name (excluded pattern)"
      ((skipped+=1))
      continue
    fi

    remember_active_dir "$skill_dir"

    for entry in "${targets[@]}"; do
      dest_root="${entry%%|*}"
      label="${entry##*|}"
      link_skill "$skill_dir" "$skill_name" "$dest_root" "$label" && ((installed+=1)) || true
    done
  done < <(find "$root" -mindepth 2 -type f -name SKILL.md -print0 | sort -z)
}

install_registry

for skill_root in "${skill_roots[@]:1}"; do
  install_from_root "$skill_root"
done

for entry in "${targets[@]}"; do
  dest_root="${entry%%|*}"
  label="${entry##*|}"
  while IFS= read -r -d '' link; do
    current="$(readlink "$link")"
    case "$current/" in
      "$SCRIPT_DIR"/*)
        if ! is_active_dir "$current"; then
          echo "  REMOVE [$label]: $(basename "$link") → $current"
          rm "$link"
          ((removed+=1))
        fi
        ;;
    esac
  done < <(find "$dest_root" -maxdepth 1 -type l -print0)
done

echo ""
echo "Done: $installed linked, $skipped skipped, $removed removed"

# Verify no broken symlinks
broken=0
for entry in "${targets[@]}"; do
  dest_root="${entry%%|*}"
  while IFS= read -r -d '' link; do
    if [ ! -e "$link" ]; then
      echo "  BROKEN: $link → $(readlink "$link")"
      ((broken+=1))
    fi
  done < <(find "$dest_root" -maxdepth 1 -type l -print0)
done

if [ "$broken" -gt 0 ]; then
  echo "WARNING: $broken broken symlink(s) detected"
else
  echo "All symlinks valid."
fi

if [ -d "$ANTIGRAVITY_CONFIG" ]; then
  sync_antigravity_skills
fi
