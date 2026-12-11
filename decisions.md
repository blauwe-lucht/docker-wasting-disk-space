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
- **Analyzer in Python, demo in Bash**: tracking whiteouts across layers needs
  state, and `tarfile` reads layer entries exactly; `demo.sh` stays a plain
  sequence of commands.
- **Standard library only (`unittest`, `tarfile`, `json`)**: nothing to
  install.
- **Pure `find_waste` on in-memory layers**: unit tests cover whiteout rules,
  including opaque whiteouts that BuildKit does not produce, without Docker.
- **Scope is deleted files and folders**: files that are overwritten but never
  deleted also waste space; that is a possible extension.
- **Fully type-hinted Python, clean under Pyright strict**: Pylance (Pyright)
  is the available checker; strict mode catches `None` returns such as
  `tarfile.extractfile()`.
