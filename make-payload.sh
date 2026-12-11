#!/usr/bin/env bash
# Random data does not compress, so the size of payload.tgz is easy to spot in image layers.
set -euo pipefail
cd "$(dirname "$0")"

readonly SIZE_MB="${1:-100}"

workdir="$(mktemp -d)"
trap 'rm -rf "$workdir"' EXIT

mkdir "$workdir/payload"
head -c "${SIZE_MB}M" /dev/urandom > "$workdir/payload/data.bin"
tar -czf payload.tgz -C "$workdir" payload
ls -lh payload.tgz
