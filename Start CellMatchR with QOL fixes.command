#!/bin/bash
# Mac: double-click to open CellMatchR with the Sriram QOL fixes plugin.
# Finds the CellMatchR folder (remembered after the first time) and CellMatchR's Python, then runs start_qol.py,
# which is next to this file. Nothing in the CellMatchR folder is changed, and CellMatchR's normal icon still opens
# plain CellMatchR. Written by Claude (AI) for P36, 17 Dec 2026.

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REMEMBER="$HOME/.cellmatchr/sriram_qol_cellmatchr_dir.txt"
stop() { echo; echo "$1"; read -r -p "Press Enter to close." _; exit 1; }
is_cmr() { [ -n "$1" ] && [ -f "$1/cellmatchr/launcher.py" ]; }

ROOT=""
for d in "$CELLMATCHR_DIR" "$(cat "$REMEMBER" 2>/dev/null)" \
         "$(cat "$HOME/.cellmatchr/atlas_match_cellmatchr_dir.txt" 2>/dev/null)"; do
  if is_cmr "$d"; then ROOT="$d"; break; fi
done
if [ -z "$ROOT" ]; then
  read -r -p "Drag the CellMatchR folder (the one containing 'cellmatchr' and 'scripts') here and press Enter: " d
  d="${d%"${d##*[![:space:]]}"}"; d="${d//\\/}"; d="${d#\'}"; d="${d%\'}"; d="${d%/}"
  is_cmr "$d" && ROOT="$d"
fi
[ -n "$ROOT" ] || stop "ERROR: that folder does not contain cellmatchr/launcher.py."
mkdir -p "$(dirname "$REMEMBER")" && echo "$ROOT" > "$REMEMBER"

# CellMatchR's Python: the folder CellMatchR's setup recorded, otherwise the conda environment "cellmatchr"
PY=""
for env in "$CELLMATCHR_MACOS_ENV" "$(head -1 "$ROOT/.cellmatchr-runtime-macos" 2>/dev/null)" \
           "$(conda info --base 2>/dev/null)/envs/cellmatchr" "$HOME/miniconda3/envs/cellmatchr" \
           "$HOME/miniforge3/envs/cellmatchr" "$HOME/anaconda3/envs/cellmatchr" \
           "/opt/homebrew/Caskroom/miniconda/base/envs/cellmatchr" "/opt/miniconda3/envs/cellmatchr" \
           "/opt/anaconda3/envs/cellmatchr"; do
  if [ -n "$env" ] && [ -x "$env/bin/python" ]; then PY="$env/bin/python"; break; fi
done
[ -n "$PY" ] || stop "ERROR: CellMatchR's Python environment was not found. Does CellMatchR open with its normal icon?"

echo "CellMatchR: $ROOT"; echo "Python:     $PY"; echo "Keep this window open while you work."
cd "$ROOT" || stop "ERROR: cannot open $ROOT"
export CELLMATCHR_MANAGED_RUNTIME=1            # as CellMatchR's own launcher does
"$PY" -u "$HERE/start_qol.py" "$ROOT" || stop "CellMatchR stopped with an error (see above)."
