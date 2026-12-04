#!/bin/sh
# Link the skills in this clone into the folders agents load skills from, and the
# agents into Claude Code's agents folder. Run it again after a pull to pick up added
# or removed skills. See SPEC-install-script.md.
#
# Based on scripts/install-local.sh in testobsessed/exploratory-testing-skills (MIT).

set -eu

REPO_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
CLAUDE_SKILLS=${CLAUDE_SKILLS_DIR:-"$HOME/.claude/skills"}
AGENTS_SKILLS=${AGENTS_SKILLS_DIR:-"$HOME/.agents/skills"}
CLAUDE_AGENTS=${CLAUDE_AGENTS_DIR:-"$HOME/.claude/agents"}
TAB=$(printf '\t')

work_dir=$(mktemp -d "${TMPDIR:-/tmp}/skills-install.XXXXXX")
trap 'rm -rf "$work_dir"' EXIT HUP INT TERM

# The loops below read the item lists on stdin, so keep the user's answers on fd 3.
exec 3<&0

for dir in "$REPO_DIR"/*/; do
    [ -f "$dir/SKILL.md" ] || continue
    dir=${dir%/}
    printf '%s\t%s\n' "$(basename -- "$dir")" "$dir"
done > "$work_dir/skills"

for file in "$REPO_DIR"/agents/*.md; do
    [ -f "$file" ] || continue
    printf '%s\t%s\n' "$(basename -- "$file")" "$file"
done > "$work_dir/agents"

link_one() {
    name=$1 target=$2 link=$3

    if [ -L "$link" ]; then
        existing=$(readlink "$link")
        if [ "$existing" = "$target" ]; then
            printf 'unchanged  %s\n' "$name"
            return
        fi
        printf '%s points to %s\nRepoint it to %s? [y/N] ' "$name" "$existing" "$target"
        answer=
        read -r answer <&3 || true
        if [ "$answer" = y ] || [ "$answer" = Y ]; then
            ln -sfn "$target" "$link"
            printf 'repointed  %s\n' "$name"
        else
            printf 'conflict   %s (left pointing to %s)\n' "$name" "$existing" >&2
        fi
    elif [ -e "$link" ]; then
        printf 'conflict   %s (a real file or folder, left untouched)\n' "$name" >&2
    else
        ln -s "$target" "$link"
        printf 'installed  %s\n' "$name"
    fi
}

install_to() {
    label=$1 items=$2 dest=$3
    manifest="$dest/.skills-install-links"

    mkdir -p "$dest"
    printf '%s (%s)\n' "$label" "$dest"

    while IFS=$TAB read -r name target; do
        link_one "$name" "$target" "$dest/$name"
    done < "$items"

    # Remove links an earlier run made for items that have left the repo, but only
    # while they still point where that run put them.
    if [ -f "$manifest" ]; then
        while IFS=$TAB read -r name target; do
            [ -n "$name" ] || continue
            awk -F '\t' -v n="$name" '$1 == n { found = 1 } END { exit !found }' "$items" && continue
            if [ -L "$dest/$name" ] && [ "$(readlink "$dest/$name")" = "$target" ]; then
                rm "$dest/$name"
                printf 'removed    %s\n' "$name"
            else
                printf 'preserved  %s (changed since it was installed)\n' "$name" >&2
            fi
        done < "$manifest"
    fi

    cp "$items" "$manifest"
}

install_to "Claude Code skills" "$work_dir/skills" "$CLAUDE_SKILLS"
if [ "$AGENTS_SKILLS" = "$CLAUDE_SKILLS" ]; then
    printf 'Other agents use the same folder; skipped.\n'
else
    install_to "Other agents' skills" "$work_dir/skills" "$AGENTS_SKILLS"
fi
install_to "Claude Code agents" "$work_dir/agents" "$CLAUDE_AGENTS"
