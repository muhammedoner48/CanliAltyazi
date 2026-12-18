import unittest
from pathlib import Path

from build_exe import include


class PackagingTests(unittest.TestCase):
    def test_keep_torch_runtime_imports(self):
        self.assertTrue(include(Path("torchgen/__init__.py")))
        self.assertTrue(include(Path("torch/nn/modules/module.py")))
        self.assertFalse(include(Path("torch/include/torch/torch.h")))

    def test_whisper_gpu_libraries(self):
        for name in ("cublas64_12", "cublasLt64_12", "cudnn64_9", "cudart64_12"):
            self.assertTrue(include(Path("nvidia") / (name + ".dll")))
        self.assertFalse(include(Path("nvidia/cudnn/bin/cudnn_adv64_9.dll")))
