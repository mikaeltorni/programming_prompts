#!/usr/bin/env bash
# Verify the vendored installer support pins its framework ref to the manifest
# source_revision and refuses to source any downloaded framework file whose
# sha256 does not match the repository's own .installer-support/manifest.json.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
support="$repo_root/.installer-support"
pin="$(python3 - "$support/manifest.json" <<'PY'
import json, sys
print(json.load(open(sys.argv[1]))['source_revision'])
PY
)"

# 1. The loader default (and an empty override) is the pinned manifest revision.
default_ref="$(bash -c 'source "$1/component_loader.sh" >/dev/null 2>&1; printf "%s" "$ISC_FUNCTIONS_REF"' _ "$support")"
[[ "$default_ref" == "$pin" ]] || { printf 'FAIL: default ISC_FUNCTIONS_REF=%s, expected pin %s\n' "$default_ref" "$pin" >&2; exit 1; }
empty_ref="$(ISC_FUNCTIONS_REF= bash -c 'source "$1/component_loader.sh" >/dev/null 2>&1; printf "%s" "$ISC_FUNCTIONS_REF"' _ "$support")"
[[ "$empty_ref" == "$pin" ]] || { printf 'FAIL: empty ISC_FUNCTIONS_REF=%s, expected pin %s\n' "$empty_ref" "$pin" >&2; exit 1; }
[[ "$default_ref" != master && "$default_ref" != main ]] || { printf 'FAIL: ref still defaults to a branch name\n' >&2; exit 1; }

# 2. The runtime pins the same ref for its menu download URL.
runtime_ref="$(bash -c 'source "$1/component_runtime.sh" >/dev/null 2>&1; printf "%s" "$ISC_FUNCTIONS_REF"' _ "$support")"
[[ "$runtime_ref" == "$pin" ]] || { printf 'FAIL: runtime ISC_FUNCTIONS_REF=%s, expected pin %s\n' "$runtime_ref" "$pin" >&2; exit 1; }

# 3. manifest.json hashes match the vendored files.
python3 - "$support" <<'PY'
import hashlib, json, sys
from pathlib import Path
support = Path(sys.argv[1])
manifest = json.loads((support / 'manifest.json').read_text())
for name, expected in manifest['files'].items():
    actual = hashlib.sha256((support / name).read_bytes()).hexdigest()
    assert actual == expected, f'{name}: manifest {expected} != actual {actual}'
print('manifest hashes OK')
PY

# 4. Downloaded framework files are sha256-verified before sourcing: a tampered
#    download aborts activation and is removed from the cache; an honest one works.
scratch="$(mktemp -d)"
trap 'rm -rf -- "$scratch"' EXIT
mkdir -p "$scratch/bin" "$scratch/home" "$scratch/empty-repo" "$scratch/support"
cp "$support/component_loader.sh" "$support/manifest.json" "$scratch/support/"
cat >"$scratch/bin/curl" <<'EOF'
#!/usr/bin/env bash
# Test double: serve each requested support file from the real vendored copy,
# optionally tampering with component_runtime.sh.
out="" url=""
while (($#)); do
  case "$1" in
    -o) out="$2"; shift 2 ;;
    -*) shift ;;
    *) url="$1"; shift ;;
  esac
done
name="${url##*/}"
cat "$SUPPORT_DIR/$name" >"$out"
if [[ "${CURL_TAMPER:-0}" == "1" && "$name" == "component_runtime.sh" ]]; then
  printf '\n# tampered\n' >>"$out"
fi
EOF
chmod +x "$scratch/bin/curl"

run_activation() {
  HOME="$scratch/home" PATH="$scratch/bin:$PATH" SCRIPT_DIR="$scratch/empty-repo"     SUPPORT_DIR="$support" CURL_TAMPER="$1" XDG_CACHE_HOME="$scratch/cache-$1"     bash -c 'source "$0/component_loader.sh" >/dev/null 2>&1; isc_activate_components >/dev/null 2>&1; printf "%s" "$?"' "$scratch/support"
}

good_rc="$(run_activation 0)"
[[ "$good_rc" == "0" ]] || { printf 'FAIL: honest download was rejected (rc=%s)\n' "$good_rc" >&2; exit 1; }
bad_rc="$(run_activation 1)"
[[ "$bad_rc" != "0" ]] || { printf 'FAIL: tampered download was sourced\n' >&2; exit 1; }
[[ ! -f "$scratch/cache-1/installation_scripts/components/component_runtime.sh" ]] \
  || { printf 'FAIL: unverified file left in cache\n' >&2; exit 1; }

printf 'PASS: pinned ref (%s) enforced and sha256-verified downloads only\n' "$pin"
