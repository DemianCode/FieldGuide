#!/usr/bin/env bash
# Works out the version for a release-kit run and prints `name=`, `tag=`, `code=` and
# `prerelease=` lines (the kit appends them to $GITHUB_OUTPUT). Run from the Gradle root.
#
#   next-version.sh <release|dev|debug> [requested_version] [patch|minor|major]
#
# release  The next stable version. With a requested version (e.g. 1.2.0), that one, unless it
#          is already tagged. Otherwise the latest vX.Y.Z tag stepped by the bump (patch by
#          default: 0.1.3 -> 0.1.4, minor -> 0.2.0, major -> 1.0.0). With no release yet, the
#          first one is appVersionName from gradle.properties, or 0.1.0.
# dev      A signed prerelease named after the latest release (0.1.3-dev.42), tagged dev-42.
#          Never uses up a version number.
# debug    A debug-key prerelease tagged <next release>-debug.<run> (v0.1.4-debug.42).
#
# versionCode (VERSION_CODE_SCHEME):
#   semver      (default) MAJOR*10000 + MINOR*100 + PATCH, so v1.2.3 -> 10203. Comes from the
#               version alone, so it survives renamed workflows and moved repos. dev and debug
#               builds get the latest release's code: they install over it, and the next release
#               still installs over them. MINOR and PATCH must stay below 100.
#   run_number  GITHUB_RUN_NUMBER + VERSION_CODE_OFFSET.
#
# Tags come from `git ls-remote`, so a shallow checkout is fine. Set VERSION_TAGS to a
# newline-separated list to override (used for testing).
set -euo pipefail

build_type="${1:?usage: next-version.sh <release|dev|debug> [version] [patch|minor|major]}"
requested="${2:-}"
requested="${requested#v}"
bump="${3:-patch}"
bump="${bump:-patch}"
scheme="${VERSION_CODE_SCHEME:-semver}"
run_number="${GITHUB_RUN_NUMBER:-0}"
offset="${VERSION_CODE_OFFSET:-0}"
semver='^[0-9]+\.[0-9]+\.[0-9]+$'

fail() { echo "::error::$*" >&2; exit 1; }

case "$build_type" in release|dev|debug) ;; *) fail "build_type must be release, dev or debug, not '$build_type'" ;; esac
case "$bump" in patch|minor|major) ;; *) fail "bump must be patch, minor or major, not '$bump'" ;; esac
case "$scheme" in semver|run_number) ;; *) fail "version_code_scheme must be semver or run_number, not '$scheme'" ;; esac

if [ -n "${VERSION_TAGS+x}" ]; then
  tags="$VERSION_TAGS"
else
  tags=$(git ls-remote --tags --refs origin | sed 's#.*refs/tags/##')
fi

# Plain vX.Y.Z tags only; dev, debug and anything else are ignored.
latest=$(printf '%s\n' "$tags" | sed -n 's/^v\([0-9]*\.[0-9]*\.[0-9]*\)$/\1/p' | sort -V | tail -n 1)

initial=$(sed -n 's/^appVersionName=//p' gradle.properties 2>/dev/null || true)
initial="${initial:-0.1.0}"
[[ "$initial" =~ $semver ]] || fail "appVersionName in gradle.properties ('$initial') is not X.Y.Z"

if [ -n "$latest" ]; then
  IFS=. read -r major minor patch <<< "$latest"
  case "$bump" in
    major) next="$((major + 1)).0.0" ;;
    minor) next="$major.$((minor + 1)).0" ;;
    patch) next="$major.$minor.$((patch + 1))" ;;
  esac
else
  next="$initial"
fi

if [ -n "$requested" ]; then
  [[ "$requested" =~ $semver ]] || fail "Version '$requested' must look like 1.2.3"
  if printf '%s\n' "$tags" | grep -qx "v$requested"; then
    fail "v$requested is already released. Leave the version blank to get v$next."
  fi
  if [ -n "$latest" ] && [ "$(printf '%s\n%s\n' "$latest" "$requested" | sort -V | tail -n 1)" != "$requested" ]; then
    echo "::warning::$requested is lower than the latest release ($latest); phones won't offer it as an update." >&2
  fi
  next="$requested"
fi

semver_code() {
  local ma mi pa
  IFS=. read -r ma mi pa <<< "$1"
  if [ "$mi" -ge 100 ] || [ "$pa" -ge 100 ]; then
    fail "$1 can't be turned into a versionCode: minor and patch must stay below 100 (or use version_code_scheme: run_number)"
  fi
  echo $(( ma * 10000 + mi * 100 + pa ))
}

case "$build_type" in
  release)
    name="$next"; tag="v$next"; prerelease=false ;;
  dev)
    base="${latest:-$initial}"
    name="$base-dev.$run_number"; tag="dev-$run_number"; prerelease=true ;;
  debug)
    name="$next-debug.$run_number"; tag="v$name"; prerelease=true ;;
esac

if [ "$scheme" = run_number ]; then
  code=$(( run_number + offset ))
elif [ "$build_type" = release ]; then
  code=$(semver_code "$next")
else
  code=$(semver_code "${latest:-$initial}")
fi

echo "name=$name"
echo "tag=$tag"
echo "code=$code"
echo "prerelease=$prerelease"
