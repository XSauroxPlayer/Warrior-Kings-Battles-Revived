#!/bin/sh
# Headless Ghidra: import each module of decomp/bin and export decomp/<module>/all.c, functions.tsv, strings.tsv.
ROOT="$(cd "$(dirname "$0")/../.." && pwd -W)"
GH="${GHIDRA:?set GHIDRA to the Ghidra folder}"
export JAVA_HOME="${JAVA_HOME:?set JAVA_HOME to a JDK}"
for m in "$@"; do
  "$GH/support/analyzeHeadless.bat" "$ROOT/decomp/ghidra" wkb -import "$ROOT/decomp/bin/$m" -overwrite \
    -scriptPath "$ROOT/tools/ghidra" -postScript ExportDecomp.java "$ROOT/decomp/${m%.*}" > "$ROOT/decomp/ghidra_${m%.*}.log" 2>&1
  echo "$m done: $?"
done
