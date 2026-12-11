# docker-wasting-disk-space

A teaching demo. It proves that `COPY x.tgz` followed by
`RUN tar ... && rm x.tgz` leaves the tgz in the COPY layer, and shows three
fixes: a multistage build, `RUN --mount=type=bind` and `ADD`.

- Run: `./demo.sh` (needs Docker with BuildKit; `payload.tgz` is generated
  and is not source)
- Analyzer: `./wasted_space.py IMAGE` shows space wasted by deleted files,
  largest first
- Tests: `python3 -m unittest discover -s tests` (fixture tests need Docker)
- Overview: [README.md](README.md)
- Decisions: [decisions.md](decisions.md)
