#!/usr/bin/env python3
"""Show how much space an image wastes on files that a higher layer deletes.

Deleting a file in a layer only adds a whiteout marker; the lower layer that
holds the file still ships it. Usage: wasted_space.py IMAGE
"""

import json
import subprocess
import sys
import tarfile
import tempfile
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import IO, Any

WHITEOUT_PREFIX = ".wh."
OPAQUE_MARKER = ".wh..wh..opq"
MAX_COMMAND_WIDTH = 70
SIZE_UNITS = ("KiB", "MiB", "GiB", "TiB")
BYTES_PER_UNIT = 1024


@dataclass(frozen=True)
class Entry:
    path: str
    size: int
    is_dir: bool


@dataclass(frozen=True)
class Layer:
    label: str
    command: str
    entries: tuple[Entry, ...]


@dataclass(frozen=True)
class Waste:
    path: str
    size: int
    copies: int
    added_in: tuple[str, ...]
    deleted_in: str


@dataclass(frozen=True)
class StoredCopy:
    path: str
    size: int
    layer: str


@dataclass(frozen=True)
class Deletion:
    path: str
    contents_only: bool

    @property
    def label(self) -> str:
        return f"{self.path}/*" if self.contents_only else self.path

    def hides(self, path: str) -> bool:
        is_target = path == self.path and not self.contents_only
        return is_target or path.startswith(f"{self.path}/")


def find_waste(layers: Iterable[Layer]) -> list[Waste]:
    stored: list[StoredCopy] = []
    waste: list[Waste] = []
    for layer in layers:
        for deletion in deletions_in(layer):
            hidden = [copy for copy in stored if deletion.hides(copy.path)]
            stored = [copy for copy in stored if not deletion.hides(copy.path)]
            if hidden:
                waste.append(summarize(deletion, hidden, layer.label))
        stored.extend(stored_copies_in(layer))
    return sorted(waste, key=lambda item: item.size, reverse=True)


def deletions_in(layer: Layer) -> list[Deletion]:
    candidates = (to_deletion(entry.path) for entry in layer.entries)
    return [deletion for deletion in candidates if deletion]


def to_deletion(path: str) -> Deletion | None:
    marker = PurePosixPath(path)
    if marker.name == OPAQUE_MARKER:
        return Deletion(str(marker.parent), contents_only=True)
    if marker.name.startswith(WHITEOUT_PREFIX):
        target = marker.parent / marker.name.removeprefix(WHITEOUT_PREFIX)
        return Deletion(str(target), contents_only=False)
    return None


def stored_copies_in(layer: Layer) -> list[StoredCopy]:
    return [
        StoredCopy(entry.path, entry.size, layer.label)
        for entry in layer.entries
        if not entry.is_dir and not to_deletion(entry.path)
    ]


def summarize(
    deletion: Deletion, hidden: Sequence[StoredCopy], deleted_in: str
) -> Waste:
    return Waste(
        path=deletion.label,
        size=sum(copy.size for copy in hidden),
        copies=len(hidden),
        added_in=tuple(dict.fromkeys(copy.layer for copy in hidden)),
        deleted_in=deleted_in,
    )


def read_layers(image: str) -> list[Layer]:
    with tempfile.TemporaryDirectory() as workdir:
        archive = Path(workdir) / "image.tar"
        subprocess.run(["docker", "image", "save", "-o", archive, image], check=True)
        with tarfile.open(archive) as saved_image:
            return layers_of(saved_image)


def layers_of(saved_image: tarfile.TarFile) -> list[Layer]:
    manifest = read_json(saved_image, "manifest.json")[0]
    commands = layer_commands(read_json(saved_image, manifest["Config"]))
    blobs = zip(manifest["Layers"], commands, strict=True)
    return [
        read_layer(saved_image, blob, f"L{number}", command)
        for number, (blob, command) in enumerate(blobs, start=1)
    ]


def read_json(saved_image: tarfile.TarFile, path: str) -> Any:
    return json.load(open_member(saved_image, path))


def open_member(saved_image: tarfile.TarFile, path: str) -> IO[bytes]:
    member = saved_image.extractfile(path)
    if member is None:
        raise ValueError(f"{path} in the saved image is not a regular file")
    return member


def layer_commands(config: dict[str, Any]) -> list[str]:
    return [
        step.get("created_by", "")
        for step in config["history"]
        if not step.get("empty_layer")
    ]


def read_layer(
    saved_image: tarfile.TarFile, blob: str, label: str, command: str
) -> Layer:
    with tarfile.open(fileobj=open_member(saved_image, blob), mode="r:*") as layer:
        entries = tuple(to_entry(member) for member in layer)
    return Layer(label, command, entries)


def to_entry(member: tarfile.TarInfo) -> Entry:
    path = member.name.removeprefix("./").rstrip("/")
    size = member.size if member.isfile() else 0
    return Entry(path, size, member.isdir())


def format_size(size: int) -> str:
    if size < BYTES_PER_UNIT:
        return f"{size} B"
    scaled = float(size)
    unit = SIZE_UNITS[0]
    for unit in SIZE_UNITS:
        scaled /= BYTES_PER_UNIT
        if scaled < BYTES_PER_UNIT:
            break
    return f"{scaled:.1f} {unit}"


def format_report(layers: Sequence[Layer], waste: Sequence[Waste]) -> str:
    sections = [format_layers(layers)]
    if waste:
        sections.append(format_waste_table(waste))
        sections.append(f"Total wasted: {format_size(sum(w.size for w in waste))}")
    else:
        sections.append("No space wasted by deleted files or folders.")
    return "\n\n".join(sections)


def format_layers(layers: Sequence[Layer]) -> str:
    lines = ["Layers (bottom to top):"]
    lines += [f"  {layer.label:<4} {shorten(layer.command)}" for layer in layers]
    return "\n".join(lines)


def shorten(text: str) -> str:
    if len(text) <= MAX_COMMAND_WIDTH:
        return text
    return text[: MAX_COMMAND_WIDTH - 1] + "…"


def format_waste_table(waste: Sequence[Waste]) -> str:
    header = ("SIZE", "COPIES", "PATH", "ADDED IN", "DELETED IN")
    rows = [
        (format_size(w.size), str(w.copies), w.path, ",".join(w.added_in), w.deleted_in)
        for w in waste
    ]
    widths = [max(len(row[i]) for row in [header, *rows]) for i in range(len(header))]
    return "\n".join(
        "  ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip()
        for row in [header, *rows]
    )


def main(argv: Sequence[str]) -> int:
    if len(argv) != 2:
        print(f"Usage: {argv[0]} IMAGE", file=sys.stderr)
        return 2
    layers = read_layers(argv[1])
    print(format_report(layers, find_waste(layers)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
