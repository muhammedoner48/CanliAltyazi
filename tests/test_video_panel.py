import tkinter as tk
import unittest
from unittest.mock import patch

from main import App
from video import Cue, Video


class VideoPanelTests(unittest.TestCase):
    def test_second_pass_can_be_disabled_and_original_restored(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        with patch("main.Overlay"):
            app = App(root)
        app.select_tab(2)
        panel = app.video
        self.assertEqual(app.translation.get(), "Otomatik")
        self.assertTrue(panel.check_translation.get())
        panel.check_button.invoke()
        panel.url.set("https://example.org/demo")
        with patch("main.VideoWorker.start"):
            app.start()
            self.assertEqual(app.worker.settings[3], "Otomatik")
            self.assertFalse(app.worker.review)
        panel.load(Video(panel.url.get(), "Test", 5000, [Cue(0, 5000, "Hi", "Selam", "Merhaba")]))
        app.finish()
        panel.edit.invoke()
        dialog = root.grab_current()
        for action in ("İlk çeviriyi kullan", "Uygula"):
            next(b for row in dialog.winfo_children() for b in row.winfo_children()
                 if isinstance(b, tk.Button) and b.cget("text") == action).invoke()
        self.assertIn("Merhaba", panel.result.srt())
        self.assertEqual(panel.result.at(100).text, "Merhaba")

    def test_review_updates_video_and_export_only_on_apply(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        with patch("main.Overlay"):
            app = App(root)
        app.select_tab(2)
        panel = app.video
        panel.load(Video("", "Test", 5000, [Cue(0, 5000, "Hi", "Eski")]))
        app.finish()
        for action in ("Vazgeç", "Uygula"):
            panel.edit.invoke()
            dialog = root.grab_current()
            editor = next(w for w in dialog.winfo_children()
                          if isinstance(w, tk.Text) and w.cget("state") == "normal")
            editor.delete("1.0", "end")
            editor.insert("1.0", "Merhaba")
            self.assertIn("Eski", panel.result.srt())
            next(b for row in dialog.winfo_children() for b in row.winfo_children()
                 if isinstance(b, tk.Button) and b.cget("text") == action).invoke()
        self.assertEqual(panel.result.at(100).text, "Merhaba")
        self.assertIn("Merhaba", panel.result.srt())
        self.assertEqual(app.preview.content[0], "Merhaba")

    def test_seek_pause_and_change_link(self):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        root.withdraw()
        with patch("main.Overlay"):
            app = App(root)
        app.select_tab(2)
        panel = app.video
        panel.url.set("https://example.org/video")
        panel.load(Video(panel.url.get(), "Test", 65000, [
            Cue(0, 1000, "One", "Bir"), Cue(3000, 5000, "Two", "İki"),
        ]))
        app.finish()
        self.assertEqual(panel.total.get(), "00:01:05")
        self.assertEqual(app.preview.content[:2], ("Bir", "One"))

        panel.slider.set(3500)
        self.assertEqual(panel.elapsed.get(), "00:00:03")
        self.assertEqual(app.preview.content[:2], ("İki", "Two"))
        app.overlay.show.assert_not_called()
        with patch("main.time.monotonic", return_value=10):
            panel.toggle()
            panel.tick()
            panel.toggle()
        self.assertFalse(panel.playing)
        self.assertEqual(app.preview.content[:2], ("İki", "Two"))
        panel.slider.set(5000)
        self.assertEqual(app.preview.content[1], "—")

        panel.url.set("")
        self.assertIsNone(panel.result)
        self.assertEqual(panel.total.get(), "--:--:--")
        self.assertEqual(panel.elapsed.get(), "00:00:00")
        self.assertTrue(panel.slider.instate(["disabled"]))

    def test_video_dubbing_stops_before_live_capture(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        with patch("main.Overlay"), patch("main.Dubbing") as dubbing, patch("main.LiveWorker"):
            app = App(root)
            app.select_tab(2)
            panel = app.video
            panel.load(Video("", "Test", 5000, [Cue(0, 5000, "Hi", "Merhaba")]))
            app.finish()
            panel.toggle()
            panel.tick()
            dubbing.assert_not_called()
            panel.dub_button.invoke()
            panel.tick()
            dubbing.return_value.update.assert_called_once()
            app.select_tab(0)
            app.start()
            dubbing.return_value.close.assert_called_once()
            self.assertIsNone(panel.dub)
