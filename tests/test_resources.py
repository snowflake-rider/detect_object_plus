"""Installed-package resources and writable data directory contracts."""

from importlib.resources import files
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from odia.models.model_config import configured_yolo_world_weights_path
from odia.paths import data_directory


class ResourceTests(unittest.TestCase):
    def test_model_weights_follow_writable_data_override(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.dict("os.environ", {"ODIA_DATA_DIR": directory}),
        ):
            self.assertEqual(
                configured_yolo_world_weights_path(),
                Path(directory).resolve() / "models/yolov8s-worldv2.pt",
            )
            self.assertEqual(data_directory(), Path(directory).resolve())

    def test_package_contains_configuration_style_and_dictionaries(self):
        for path in (
            "resources/models.toml",
            "resources/cat_meow.wav",
            "desktop/theme.qss",
            "speech/class_names.json",
            "speech/korean_class_names.json",
            "story/story_schema.json",
        ):
            with self.subTest(path=path):
                self.assertTrue(files("odia").joinpath(path).is_file())
