#!/usr/bin/env bash
# Verify the vendored installer support pins its framework commit ref inside
# the vendored support files, records the export content digest as the
# manifest source_revision, and refuses to source any downloaded framework
# file whose sha256 does not match the repository's own
# .installer-support/manifest.json.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
support="$repo_root/.installer-support"
pin="$(python3 - "$support/manifest.json" <<'PY'
import json, sys
print(json.load(open(sys.argv[1]))['source_revision'])
PY
)"

# 1. The loader default (and an empty override) is a full pinned commit SHA,
#    never a branch name, and that exact ref is embedded in the vendored
#    support files (searched across all of .installer-support).
default_ref="$(bash -c 'source "$1/component_loader.sh" >/dev/null 2>&1; printf "%s" "$ISC_FUNCTIONS_REF"' _ "$support")"
empty_ref="$(ISC_FUNCTIONS_REF= bash -c 'source "$1/component_loader.sh" >/dev/null 2>&1; printf "%s" "$ISC_FUNCTIONS_REF"' _ "$support")"
[[ "$default_ref" == "$empty_ref" ]] || { printf 'FAIL: empty ISC_FUNCTIONS_REF=%s overrides default %s\n' "$empty_ref" "$default_ref" >&2; exit 1; }
[[ "$default_ref" =~ ^[0-9a-f]{40}$ ]] || { printf 'FAIL: default ISC_FUNCTIONS_REF=%s is not a full commit SHA\n' "$default_ref" >&2; exit 1; }
[[ "$default_ref" != master && "$default_ref" != main ]] || { printf 'FAIL: ref still defaults to a branch name\n' >&2; exit 1; }
grep -rlF -- "$default_ref" "$support" >/dev/null 2>&1 || { printf 'FAIL: pinned ref %s not found in any .installer-support file\n' "$default_ref" >&2; exit 1; }

# 1b. The manifest source_revision is the sha256 content digest of exactly the
#     vendored support files named in the manifest.
python3 - "$support" <<'PY'
import hashlib, json, sys
from pathlib import Path
support = Path(sys.argv[1])
manifest = json.loads((support / 'manifest.json').read_text())
digest = hashlib.sha256(b''.join(
    name.encode() + b'\0' + (support / name).read_bytes()
    for name in sorted(manifest['files'])
)).hexdigest()
assert manifest['source_revision'] == 'sha256:' + digest, \
    f'source_revision {manifest["source_revision"]} != recomputed sha256:{digest}'
print('manifest source_revision content digest OK')
PY

# 2. The runtime pins the same ref for its menu download URL: its pinned
#    fallback equals the loader default, and after the loader ran the runtime
#    resolves the same ISC_FUNCTIONS_REF. The pin lives in the runtime entry and
#    its sibling modules, so search across all of .installer-support.
runtime_pin="$(bash -c 'source "$1/component_runtime.sh" >/dev/null 2>&1; printf "%s" "${ISC_FUNCTIONS_PINNED_REF:-}"' _ "$support")"
[[ "$runtime_pin" == "$default_ref" ]] || { printf 'FAIL: runtime ISC_FUNCTIONS_PINNED_REF=%s, expected pinned ref %s\n' "$runtime_pin" "$default_ref" >&2; exit 1; }
runtime_ref="$(bash -c 'source "$1/component_loader.sh" >/dev/null 2>&1; source "$1/component_runtime.sh" >/dev/null 2>&1; printf "%s" "$ISC_FUNCTIONS_REF"' _ "$support")"
[[ "$runtime_ref" == "$default_ref" ]] || { printf 'FAIL: runtime ISC_FUNCTIONS_REF=%s, expected pinned ref %s\n' "$runtime_ref" "$default_ref" >&2; exit 1; }
grep -rlF -- "$default_ref" "$support"/*.sh "$support"/component_runtime_*.sh >/dev/null 2>&1 \
  || { printf 'FAIL: pinned ref %s not found in runtime support modules\n' "$default_ref" >&2; exit 1; }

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
#    download aborts activation and is never sourced — not on the first run and
#    not on a repeated run over the same cache; an honest one works.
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
# Even if the unverified file remains in the cache, it must never be sourced:
# a repeated activation over the same cache must fail closed again.
bad_rc2="$(run_activation 1)"
[[ "$bad_rc2" != "0" ]] || { printf 'FAIL: cached tampered file was sourced on re-run\n' >&2; exit 1; }

printf 'PASS: pinned ref (%s) enforced and sha256-verified downloads only\n' "$pin"
