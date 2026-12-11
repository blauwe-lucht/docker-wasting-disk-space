import shutil
import subprocess
import sys
import unittest
from pathlib import Path

from wasted_space import Entry, Layer, Waste, find_waste, format_size, read_layers

PROJECT_DIR = Path(__file__).resolve().parent.parent
FIXTURE_IMAGE = "wasted-space-fixture:test"
MIB = 1024 * 1024


def file(path: str, size: int) -> Entry:
    return Entry(path, size, is_dir=False)


def folder(path: str) -> Entry:
    return Entry(path, 0, is_dir=True)


def layer(label: str, *entries: Entry) -> Layer:
    return Layer(label, f"RUN {label}", tuple(entries))


class FindWasteTest(unittest.TestCase):
    def test_reports_deleted_file(self) -> None:
        # Arrange
        layers = [
            layer("L1", file("app.tgz", 100)),
            layer("L2", file(".wh.app.tgz", 0)),
        ]

        # Act
        waste = find_waste(layers)

        # Assert
        self.assertEqual(waste, [Waste("app.tgz", 100, 1, ("L1",), "L2")])

    def test_reports_deleted_folder_as_sum_of_its_files(self) -> None:
        # Arrange
        layers = [
            layer("L1", folder("data"), file("data/a", 2), folder("data/sub")),
            layer("L2", file("data/sub/b", 3)),
            layer("L3", file(".wh.data", 0)),
        ]

        # Act
        waste = find_waste(layers)

        # Assert
        self.assertEqual(waste, [Waste("data", 5, 2, ("L1", "L2"), "L3")])

    def test_counts_every_copy_of_overwritten_file(self) -> None:
        # Arrange
        layers = [
            layer("L1", file("bin/tool", 1)),
            layer("L2", file("bin/tool", 2)),
            layer("L3", file("bin/.wh.tool", 0)),
        ]

        # Act
        waste = find_waste(layers)

        # Assert
        self.assertEqual(waste, [Waste("bin/tool", 3, 2, ("L1", "L2"), "L3")])

    def test_reports_contents_hidden_by_opaque_folder(self) -> None:
        # Arrange
        layers = [
            layer("L1", folder("cache"), file("cache/old", 4)),
            layer(
                "L2",
                folder("cache"),
                file("cache/.wh..wh..opq", 0),
                file("cache/new", 1),
            ),
        ]

        # Act
        waste = find_waste(layers)

        # Assert
        self.assertEqual(waste, [Waste("cache/*", 4, 1, ("L1",), "L2")])

    def test_ignores_files_that_are_not_deleted(self) -> None:
        # Arrange
        layers = [
            layer("L1", file("keep", 7), file("gone", 1)),
            layer("L2", file(".wh.gone", 0)),
        ]

        # Act
        waste = find_waste(layers)

        # Assert
        self.assertEqual([w.path for w in waste], ["gone"])

    def test_deleting_folder_keeps_paths_sharing_its_prefix(self) -> None:
        # Arrange
        layers = [
            layer("L1", file("data/a", 1), file("database", 9)),
            layer("L2", file(".wh.data", 0)),
        ]

        # Act
        waste = find_waste(layers)

        # Assert
        self.assertEqual(waste, [Waste("data", 1, 1, ("L1",), "L2")])

    def test_ignores_deleted_empty_folder(self) -> None:
        # Arrange
        layers = [
            layer("L1", folder("empty")),
            layer("L2", file(".wh.empty", 0)),
        ]

        # Act
        waste = find_waste(layers)

        # Assert
        self.assertEqual(waste, [])

    def test_sorts_by_size_descending(self) -> None:
        # Arrange
        layers = [
            layer("L1", file("small", 1), file("large", 3), file("medium", 2)),
            layer(
                "L2",
                file(".wh.small", 0),
                file(".wh.large", 0),
                file(".wh.medium", 0),
            ),
        ]

        # Act
        waste = find_waste(layers)

        # Assert
        self.assertEqual([w.path for w in waste], ["large", "medium", "small"])


class FormatSizeTest(unittest.TestCase):
    def test_formats_bytes(self) -> None:
        # Arrange
        size = 512

        # Act
        text = format_size(size)

        # Assert
        self.assertEqual(text, "512 B")

    def test_formats_mebibytes_with_one_decimal(self) -> None:
        # Arrange
        size = 5 * MIB

        # Act
        text = format_size(size)

        # Assert
        self.assertEqual(text, "5.0 MiB")


@unittest.skipUnless(shutil.which("docker"), "needs Docker")
class FixtureImageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        subprocess.run(
            ["docker", "build", "--quiet", "-t", FIXTURE_IMAGE,
             "-f", "tests/fixture.Dockerfile", "tests"],
            cwd=PROJECT_DIR, check=True, stdout=subprocess.DEVNULL,
        )

    @classmethod
    def tearDownClass(cls) -> None:
        subprocess.run(
            ["docker", "image", "rm", FIXTURE_IMAGE],
            check=True, stdout=subprocess.DEVNULL,
        )

    def test_finds_known_waste_in_fixture_image(self) -> None:
        # Arrange
        layers = read_layers(FIXTURE_IMAGE)

        # Act
        waste = find_waste(layers)

        # Assert
        self.assertEqual(
            [(w.path, w.size, w.copies) for w in waste],
            [
                ("deleted-dir", 5 * MIB, 2),
                ("recreated/old", 4 * MIB, 1),
                ("overwritten", 3 * MIB, 2),
                ("deleted-file", 1 * MIB, 1),
            ],
        )

    def test_cli_prints_total(self) -> None:
        # Arrange
        command = [sys.executable, "wasted_space.py", FIXTURE_IMAGE]

        # Act
        result = subprocess.run(
            command, cwd=PROJECT_DIR, check=True, capture_output=True, text=True,
        )

        # Assert
        self.assertIn("Total wasted: 13.0 MiB", result.stdout)


if __name__ == "__main__":
    unittest.main()
