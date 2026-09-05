"""Accelerator discovery must work before a CUDA context has been initialized."""

import unittest
from unittest.mock import patch

from odia.models.device_selector import DeviceSelector


class DeviceSelectorTests(unittest.TestCase):
    def test_cuda_is_selected_on_a_cold_process(self):
        with (
            patch("torch.backends.mps.is_built", return_value=False),
            patch("torch.cuda.is_available", return_value=True),
            patch("torch.cuda.is_initialized", return_value=False),
            patch("torch.cuda.get_device_name", return_value="Test CUDA"),
        ):
            result = DeviceSelector.select()
        self.assertEqual(result.device, "cuda:0")
        self.assertTrue(result.accelerator)

    def test_cpu_fallback(self):
        with (
            patch("torch.backends.mps.is_built", return_value=False),
            patch("torch.cuda.is_available", return_value=False),
        ):
            result = DeviceSelector.select()
        self.assertEqual(result.device, "cpu")
        self.assertFalse(result.accelerator)
