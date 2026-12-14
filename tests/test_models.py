import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from models import Models


class TranslationTests(unittest.TestCase):
    def setUp(self):
        self.engine = Models.__new__(Models)
        self.engine.tokenizer = Mock()
        self.engine.translator = Mock()
        self.engine.notify = Mock()
        self.engine.threads = 4
        self.engine.technical = False

    def test_software_commands_survive_translation_and_reordering(self):
        self.engine.technical = True
        self.engine._translate = Mock(return_value="CMD1 ve CMD0 komutları")
        output = self.engine.translate("Git status and npm install")
        self.assertEqual(output, "npm install ve git status komutları")
        self.engine._translate.assert_called_once_with("CMD0 and CMD1")

    def test_missing_command_marker_retries_with_original(self):
        self.engine.technical = True
        self.engine._translate = Mock(side_effect=["CMD 0", "Git durumu"])
        self.assertEqual(self.engine.translate("Git status"), "Git durumu")
        self.engine._translate.assert_called_with("Git status")

    def test_opus_keeps_first_word(self):
        self.engine.translation = "OPUS INT8"
        result = SimpleNamespace(hypotheses=[["Kitap", "masada"]])
        self.engine.translator.translate_batch.return_value = [result]

        self.engine.translate("The book is on the table.")

        self.engine.tokenizer.convert_tokens_to_ids.assert_called_once_with(["Kitap", "masada"])
        self.assertIsNone(self.engine.translator.translate_batch.call_args.kwargs["target_prefix"])

    def test_nllb_removes_only_the_language_prefix(self):
        self.engine.translation = "NLLB"
        result = SimpleNamespace(hypotheses=[["tur_Latn", "Kitap", "masada"]])
        self.engine.translator.translate_batch.return_value = [result]

        self.engine.translate("The book is on the table.")

        self.engine.tokenizer.convert_tokens_to_ids.assert_called_once_with(["Kitap", "masada"])
        prefix = self.engine.translator.translate_batch.call_args.kwargs["target_prefix"]
        self.assertEqual(prefix, [["tur_Latn"]])

    def test_opus_falls_back_when_conversion_fails(self):
        transformers = Mock()
        with (
            patch.dict(sys.modules, {"transformers": transformers}),
            patch("models.opus_source", return_value="cached-model"),
            patch("models.load_int8_translator", side_effect=OSError("disk full")),
            self.assertLogs(level="ERROR"),
        ):
            self.engine.load_opus()

        self.assertEqual(self.engine.translation, "OPUS")
        transformers.MarianMTModel.from_pretrained.assert_called_once_with("cached-model")


if __name__ == "__main__":
    unittest.main()
