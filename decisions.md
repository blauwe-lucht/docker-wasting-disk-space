# Decisions

- **Random payload data**: random bytes do not compress, so the tgz size
  (about 100 MB) is easy to see in every layer listing.
- **Proof through `docker image save`**: listing the layer tarballs shows the
  real file and its whiteout, which is stronger evidence than
  `docker history` sizes alone.
- **Recover the tgz and compare checksums**: shows that the "deleted" file can
  still be fully extracted from the image.
- **`demo.sh` asserts and exits non-zero on failure**: the demo doubles as its
  test.
- **Pinned `alpine:3.22`**: a small base image makes layer sizes easy to read,
  and pinning keeps runs reproducible.
- **Bind-mount and ADD variants included**: they show single-stage
  alternatives to the multistage fix. By default ADD unpacks only local
  archives, not downloaded ones.
