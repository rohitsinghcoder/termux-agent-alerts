#!/usr/bin/env bash
# Compile the foreground probe with no Java dependencies beyond the JDK.
set -euo pipefail
cd "$(dirname "$0")"
sdk=${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/android-sdk}}
d8=${D8_JAR:-"$sdk/build-tools/36.0.0/lib/d8.jar"}
if [[ ! -r $d8 ]]; then
  echo 'Set D8_JAR to the path of lib/d8.jar in Android SDK Build Tools.' >&2
  exit 1
fi
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
javac -Xlint:-options --release 8 -g:none -d "$work" TermuxState.java
java -cp "$d8" com.android.tools.r8.D8 --release --min-api 26 --output "$work" "$work/TermuxState.class"
cp "$work/classes.dex" agy-termux-state.dex
