#!/usr/bin/env bash
# Succeeds only if TAG is an annotated git tag with a valid signature made by the release key.
#
#   tools/verify_tag.sh TAG KEYFILE FINGERPRINT
#
# KEYFILE is the armored public key, FINGERPRINT its 40-character fingerprint. Only that key is
# trusted: a temporary, empty GnuPG home is used, so keys on this machine play no role.
# Used by .github/workflows/release.yml before anything is built or published.
set -euo pipefail

fail() { echo "::error::$1"; echo "TAG SIGNATURE CHECK FAILED: $1" >&2; exit 1; }

[ "$#" -eq 3 ] || { echo "usage: verify_tag.sh TAG KEYFILE FINGERPRINT" >&2; exit 2; }
TAG="$1"; KEYFILE="$2"; EXPECTED="$(echo "$3" | tr -d ' ' | tr '[:lower:]' '[:upper:]')"
echo "$EXPECTED" | grep -Eq '^[0-9A-F]{40}$' || fail "the fingerprint must be 40 hex characters"
[ -f "$KEYFILE" ] || fail "key file $KEYFILE not found"

KIND="$(git cat-file -t "refs/tags/$TAG" 2>/dev/null || true)"
[ -n "$KIND" ] || fail "tag $TAG does not exist"
[ "$KIND" = "tag" ] || fail "tag $TAG is not signed (it is a plain tag without a signature)"

GNUPGHOME="$(mktemp -d)"; export GNUPGHOME
trap 'gpgconf --kill gpg-agent >/dev/null 2>&1 || true; rm -rf "$GNUPGHOME"' EXIT
chmod 700 "$GNUPGHOME"
gpg --batch --quiet --import "$KEYFILE" 2>/dev/null || fail "could not import $KEYFILE"
KEYS="$(gpg --batch --with-colons --list-keys | awk -F: '$1 == "pub" {want = 1} $1 == "fpr" && want {print $10; want = 0}')"
[ "$KEYS" = "$EXPECTED" ] || fail "$KEYFILE must contain exactly the key $EXPECTED"

STATUS="$(git -c gpg.format=openpgp -c gpg.program=gpg verify-tag --raw "refs/tags/$TAG" 2>&1)" \
  || fail "tag $TAG has no valid signature from the release key"
echo "$STATUS" | grep -q '^\[GNUPG:\] GOODSIG ' || fail "tag $TAG has no good signature"
echo "$STATUS" | grep -Eq "^\[GNUPG:\] VALIDSIG .* $EXPECTED\$" \
  || fail "tag $TAG is signed, but not with the release key $EXPECTED"
echo "tag $TAG: good signature by release key $EXPECTED"
