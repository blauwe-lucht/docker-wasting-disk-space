# Deleting a file in a later layer does not shrink a Docker image

Each Dockerfile instruction adds an immutable layer. If `COPY payload.tgz`
adds the archive and a later `RUN ... && rm payload.tgz` deletes it, the RUN
layer only records a *whiteout* marker (`.wh.payload.tgz`). The COPY layer
still ships the full archive.

## Run

```sh
# Creates a 100 MB payload.tgz if missing, builds all variants and
# proves the claims; exits non-zero on failure.
./demo.sh

# Optional: recreate payload.tgz with another size in MB.
./make-payload.sh 50
```

## Variants

| Dockerfile              | Approach                               | Has tgz?  |
|-------------------------|----------------------------------------|-----------|
| `Dockerfile.naive`      | `COPY` tgz, then `RUN tar && rm`       | yes, COPY |
| `Dockerfile.multistage` | extract in a stage, `COPY --from` it   | no        |
| `Dockerfile.bindmount`  | `RUN --mount=type=bind` for one RUN    | no        |
| `Dockerfile.add`        | `ADD` unpacks a local tar archive      | no        |

## Results

| Image      | Content size | Layers on top of alpine  |
|------------|--------------|--------------------------|
| naive      | **214 MB**   | COPY 105 MB + RUN 105 MB |
| multistage | 109 MB       | COPY --from 105 MB       |
| bindmount  | 109 MB       | RUN 105 MB               |
| add        | 109 MB       | ADD 105 MB               |

## What the demo shows

1. `docker image ls`: the naive image is about 100 MB larger than the others.
2. `docker history`: the naive image has a 105 MB COPY layer *and* a 105 MB
   RUN layer.
3. `docker image save` + `tar -tf` on every layer: the naive image has
   `tmp/payload.tgz` in one layer and `tmp/.wh.payload.tgz` in the next layer.
   The other images have neither.
4. The "deleted" tgz is extracted from the naive image, and its checksum
   matches the original.

## Find wasted space in any image

`wasted_space.py` lists the files and folders that a higher layer deletes
while a lower layer still ships them, largest first:

```sh
./wasted_space.py wasting-disk-space:naive
```

```text
SIZE       COPIES  PATH             ADDED IN  DELETED IN
100.0 MiB  1       tmp/payload.tgz  L2        L3

Total wasted: 100.0 MiB
```

It first lists the layers (`L1`, `L2`, ...) with the command that made each
one. `COPIES` counts every stored copy, so a file that is overwritten and then
deleted counts twice. `dir/*` means a layer hid all earlier contents of `dir`
(an opaque whiteout). It needs Python 3.10+ and Docker; it reads the image
with `docker image save`.

Run the tests (the fixture test builds `tests/fixture.Dockerfile`):

```sh
python3 -m unittest discover -s tests
```
