# docker-wasting-disk-space

A teaching demo. It proves that `COPY x.tgz` followed by
`RUN tar ... && rm x.tgz` leaves the tgz in the COPY layer, and shows three
fixes: a multistage build, `RUN --mount=type=bind` and `ADD`.

- Run: `./demo.sh` (needs Docker with BuildKit; `payload.tgz` is generated
  and is not source)
- Overview: [README.md](README.md)
- Decisions: [decisions.md](decisions.md)
