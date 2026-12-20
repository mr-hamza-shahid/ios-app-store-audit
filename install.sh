#!/usr/bin/env bash
# Install the App Store review audit skill into an iOS / Flutter / React Native / Expo project.
#
#   bash install.sh [PROJECT_DIR] [--tools claude,cursor,agents] [--dir PATH] [--force]
#   bash install.sh --global        # Claude Code: install once for all your projects (~/.claude/skills)
#
# Run from a clone of this repo, or pipe it:
#   curl -fsSL https://raw.githubusercontent.com/mr-hamza-shahid/ios-app-store-audit/main/install.sh | bash
set -euo pipefail

REPO="${APP_STORE_AUDIT_REPO:-mr-hamza-shahid/ios-app-store-audit}"
REF="${APP_STORE_AUDIT_REF:-main}"
PROJECT="."
TOOLS="claude,cursor,agents"
SKILL_DIR=".claude/skills/app-store-audit"
FORCE=0
GLOBAL=0

while [ $# -gt 0 ]; do
  case "$1" in
    --tools) TOOLS="$2"; shift 2 ;;
    --dir) SKILL_DIR="$2"; shift 2 ;;
    --force) FORCE=1; shift ;;
    --global) GLOBAL=1; shift ;;
    -h|--help) sed -n '2,9p' "$0"; exit 0 ;;
    *) PROJECT="$1"; shift ;;
  esac
done

PROJECT="$(cd "$PROJECT" && pwd)"
if [ "$GLOBAL" -eq 1 ]; then
  PROJECT="$HOME"; SKILL_DIR=".claude/skills/app-store-audit"; TOOLS="claude"; FORCE=1
fi
if [ "$FORCE" -eq 0 ] && [ ! -d "$PROJECT/ios" ] && [ ! -f "$PROJECT/pubspec.yaml" ] && [ ! -f "$PROJECT/app.json" ] \
   && [ ! -f "$PROJECT/config.xml" ] && [ ! -f "$PROJECT/Package.swift" ] && [ ! -f "$PROJECT/Podfile" ] && [ ! -f "$PROJECT/project.yml" ] \
   && [ ! -f "$PROJECT/ProjectSettings/ProjectSettings.asset" ] && ! ls "$PROJECT"/capacitor.config.* >/dev/null 2>&1 \
   && ! ls -d "$PROJECT"/*.xcodeproj "$PROJECT"/*.xcworkspace >/dev/null 2>&1; then
  echo "This doesn't look like an iOS, Flutter, React Native, Expo, Capacitor, Cordova or Unity project root: $PROJECT" >&2
  echo "Run it from the project root, or pass --force." >&2
  exit 1
fi

# Find the source: this script's own folder, or download the repo.
SRC=""
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || true)"
if [ -n "$SCRIPT_DIR" ] && [ -f "$SCRIPT_DIR/skills/app-store-audit/SKILL.md" ]; then
  SRC="$SCRIPT_DIR"
else
  if [ "$REPO" = "OWNER/REPO" ]; then
    echo "Set APP_STORE_AUDIT_REPO=owner/repo or run install.sh from a clone." >&2; exit 1
  fi
  TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
  echo "Downloading $REPO@$REF ..."
  curl -fsSL "https://codeload.github.com/$REPO/tar.gz/refs/heads/$REF" | tar -xz -C "$TMP"
  SRC="$(find "$TMP" -maxdepth 1 -mindepth 1 -type d | head -n1)"
fi

DEST="$PROJECT/$SKILL_DIR"
mkdir -p "$DEST"
cp -R "$SRC/skills/app-store-audit/." "$DEST/"
find "$DEST" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
echo "✓ Skill files   → $SKILL_DIR/"

render() { sed "s#{{SKILL_DIR}}#$SKILL_DIR#g" "$1"; }

case ",$TOOLS," in *,claude,*)
  mkdir -p "$PROJECT/.claude/commands"
  for CMD in "$SRC"/adapters/claude/commands/*.md; do
    NAME="$(basename "$CMD")"
    if [ "$GLOBAL" -eq 1 ]; then
      sed "s#{{SKILL_DIR}}#$HOME/$SKILL_DIR#g" "$CMD" > "$PROJECT/.claude/commands/$NAME"
    else
      render "$CMD" > "$PROJECT/.claude/commands/$NAME"
    fi
  done
  echo "✓ Claude Code   → /app-store-audit and /app-store-screen-review commands (skill loads automatically from .claude/skills)"
;; esac

case ",$TOOLS," in *,cursor,*)
  mkdir -p "$PROJECT/.cursor/rules"
  render "$SRC/adapters/cursor/app-store-audit.mdc" > "$PROJECT/.cursor/rules/app-store-audit.mdc"
  echo "✓ Cursor        → .cursor/rules/app-store-audit.mdc"
;; esac

case ",$TOOLS," in *,agents,*)
  BLOCK="$(render "$SRC/adapters/AGENTS.md")"
  F="$PROJECT/AGENTS.md"
  if [ -f "$F" ] && grep -q "app-store-audit:start" "$F"; then
    python3 - "$F" "$BLOCK" <<'PY' 2>/dev/null || { awk '/app-store-audit:start/{skip=1} !skip{print} /app-store-audit:end/{skip=0}' "$F" > "$F.tmp" && mv "$F.tmp" "$F" && printf '\n%s\n' "$BLOCK" >> "$F"; }
import re, sys
path, block = sys.argv[1], sys.argv[2]
text = open(path, encoding="utf-8").read()
text = re.sub(r"<!-- app-store-audit:start -->.*?<!-- app-store-audit:end -->", lambda m: block.strip(), text, flags=re.S)
open(path, "w", encoding="utf-8").write(text)
PY
  else
    [ -f "$F" ] && printf '\n' >> "$F"
    printf '%s\n' "$BLOCK" >> "$F"
  fi
  echo "✓ AGENTS.md     → Codex, Copilot, Gemini CLI, Windsurf, Zed and other AGENTS.md tools"
;; esac

if [ "$GLOBAL" -eq 0 ] && [ -f "$PROJECT/.gitignore" ] && ! grep -q "app-store-audit.json" "$PROJECT/.gitignore"; then
  printf '\n# App Store audit output\napp-store-audit.json\n' >> "$PROJECT/.gitignore"
fi

cat <<MSG

Done. Now ask your AI tool:
  Claude Code:  /app-store-audit
  Cursor/other: "Audit this app for App Store review issues"
  Screenshot:   /app-store-screen-review (or "is this paywall or ad screen OK for the App Store?")
Or run the scanner alone:
  python3 $SKILL_DIR/scanner/app_store_audit.py . --privacy-label app-privacy-label.md --review-notes app-review-notes.md
MSG
