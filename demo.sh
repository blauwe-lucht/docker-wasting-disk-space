#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

readonly REPO=wasting-disk-space
readonly VARIANTS=(naive multistage bindmount add)
readonly TGZ_PATH=tmp/payload.tgz
readonly WHITEOUT_PATH=tmp/.wh.payload.tgz

workdir="$(mktemp -d)"
trap 'rm -rf "$workdir"' EXIT

heading() { printf '\n=== %s ===\n' "$*"; }
fail() { echo "FAIL: $*" >&2; exit 1; }

build_images() {
  heading "Building images"
  for variant in "${VARIANTS[@]}"; do
    docker build --quiet -f "Dockerfile.$variant" -t "$REPO:$variant" . >/dev/null
    echo "built $REPO:$variant"
  done
}

show_sizes() {
  heading "Image sizes"
  docker image ls "$REPO"
}

show_history() {
  local variant=$1
  heading "Layers of $REPO:$variant"
  docker history --format 'table {{.Size}}\t{{.CreatedBy}}' "$REPO:$variant"
}

export_image() {
  local variant=$1
  mkdir -p "$workdir/$variant"
  docker image save "$REPO:$variant" | tar -x -C "$workdir/$variant"
}

layer_blobs() {
  local variant=$1
  for blob in "$workdir/$variant"/blobs/sha256/*; do
    if tar -tf "$blob" >/dev/null 2>&1; then echo "$blob"; fi
  done
}

payload_entries() {
  local variant=$1
  for blob in $(layer_blobs "$variant"); do
    tar -tf "$blob" | grep 'payload\.tgz$' | sed "s|^|layer $(basename "$blob" | cut -c1-12): |" || true
  done
}

layer_containing() {
  local variant=$1 path=$2
  for blob in $(layer_blobs "$variant"); do
    if tar -tf "$blob" | grep -qx "$path"; then echo "$blob"; fi
  done
}

prove_naive_keeps_tgz() {
  heading "payload.tgz entries in the layers of $REPO:naive"
  payload_entries naive
  local blob
  blob="$(layer_containing naive "$TGZ_PATH")"
  [[ -n "$blob" ]] || fail "expected $TGZ_PATH in a layer of $REPO:naive"
  [[ -n "$(layer_containing naive "$WHITEOUT_PATH")" ]] || fail "expected whiteout $WHITEOUT_PATH"
  echo "The RUN layer only adds a whiteout marker; the COPY layer still holds the full tgz."

  heading "Recovering the 'deleted' tgz from $REPO:naive"
  echo "original : $(sha256sum < payload.tgz)"
  echo "recovered: $(tar -xOf "$blob" "$TGZ_PATH" | sha256sum)"
}

prove_no_tgz() {
  local variant=$1
  heading "payload.tgz entries in the layers of $REPO:$variant"
  [[ -z "$(payload_entries "$variant")" ]] || fail "found payload.tgz in $REPO:$variant"
  echo "none"
}

main() {
  [[ -f payload.tgz ]] || ./make-payload.sh
  build_images
  show_sizes
  for variant in "${VARIANTS[@]}"; do
    show_history "$variant"
    export_image "$variant"
  done
  prove_naive_keeps_tgz
  prove_no_tgz multistage
  prove_no_tgz bindmount
  prove_no_tgz add
  heading "PASS"
}

main
