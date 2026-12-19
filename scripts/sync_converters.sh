#!/bin/bash
# Copies the converters into altui_tool/converters (unchanged), shows what changed, records the origin in SOURCE.txt.
#   scripts/sync_converters.sh [<tag>]        release: scripts/ of an AltUI release tag (default: the newest vX.Y.Z)
# Repo: ALTUI (default ../AltUI, a checkout of the AltUI repository).
set -euo pipefail; cd "$(dirname "$0")/.."
ALTUI="${ALTUI:-../AltUI}"; DST=altui_tool/converters
FILES="bodypak.py bodybones.py bodypak_abp.py bodyscale_groups.py weaponpak.py weapon_skins.py idlepak.py idle_mods.py pak11_extract.py pakio.py oodle_kraken.py uasset_props.py uasset_pkg.py uasset_datatable.py"
# walk / run mods (walkpak) and the template helper idlepak uses since then: copied when the source has them (an older release tag
# has not - then they are removed here, and the tool offers no walk mods: detect.WALK)
# own skins of body chips: only in converters that have them
# face shape (bodypak imports facemorph): the four modules plus the slider list and fields assets/face/*.json -> face/
OPTIONAL="anim_templates.py animcurves.py walk_mods.py walkpak.py bodyskins.py skelmesh_read.py morphwrite.py facefield.py facemorph.py gazemeasure.py"
git -C "$ALTUI" rev-parse --git-dir >/dev/null 2>&1 || { echo "no AltUI repo at $ALTUI" >&2; exit 1; }
latest=$(git -C "$ALTUI" tag --list 'v[0-9]*' --sort=-version:refname | head -1)
[ -n "$latest" ] || { echo "no release tag in $ALTUI" >&2; exit 1; }
mkdir -p "$DST"
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT

tag="${1:-$latest}"
git -C "$ALTUI" rev-parse -q --verify "refs/tags/$tag" >/dev/null || { echo "no tag $tag in $ALTUI" >&2; exit 1; }
for f in $FILES; do
  git -C "$ALTUI" show "$tag:scripts/$f" > "$tmp/$f" 2>/dev/null || { echo "$tag has no scripts/$f" >&2; exit 1; }
done
for f in $OPTIONAL; do git -C "$ALTUI" show "$tag:scripts/$f" > "$tmp/$f" 2>/dev/null || rm -f "$tmp/$f"; done
for f in $(git -C "$ALTUI" ls-tree --name-only "$tag:assets/face" 2>/dev/null | grep '\.json$'); do
  mkdir -p "$tmp/face"; git -C "$ALTUI" show "$tag:assets/face/$f" > "$tmp/face/$f"
done
origin="AltUI ${tag#v}"

for f in $FILES; do
  if [ -f "$DST/$f" ]; then diff -u "$DST/$f" "$tmp/$f" || true; else echo "new: $f"; fi
  cp "$tmp/$f" "$DST/$f"
done
got=""
for f in $OPTIONAL; do
  if [ -f "$tmp/$f" ]; then
    if [ -f "$DST/$f" ]; then diff -u "$DST/$f" "$tmp/$f" || true; else echo "new: $f"; fi
    cp "$tmp/$f" "$DST/$f"; got="$got $f"
  elif [ -f "$DST/$f" ]; then echo "not in the source, removed: $f"; rm "$DST/$f"; fi
done
if [ -d "$tmp/face" ]; then   # face shape fields: replaced as a whole (a field the source dropped must go)
  diff -ru "$DST/face" "$tmp/face" 2>/dev/null || [ -d "$DST/face" ] || echo "new: face/ ($(ls "$tmp/face" | wc -l) files)"
  rm -rf "$DST/face"; cp -r "$tmp/face" "$DST/face"; got="$got face/"
elif [ -d "$DST/face" ]; then echo "not in the source, removed: face/"; rm -rf "$DST/face"; fi
{ echo "$origin"; echo "synced $(date +%F)"; echo "files: $FILES$got"; } > "$DST/SOURCE.txt"
cat "$DST/SOURCE.txt"
