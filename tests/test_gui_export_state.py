import importlib.util
import queue
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "wechat_exporter_gui.py"

spec = importlib.util.spec_from_file_location("wechat_exporter_gui", MODULE_PATH)
gui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gui)


class FakeWidget:
    def __init__(self):
        self.options = {}
        self.content = []
        self.stopped = False
        self.hidden = False

    def config(self, **kwargs):
        self.options.update(kwargs)

    def stop(self):
        self.stopped = True

    def pack_forget(self):
        self.hidden = True

    def delete(self, *args):
        self.content.clear()

    def insert(self, *args):
        if len(args) >= 2:
            self.content.append(str(args[1]))


class FakeMessageBox:
    def __init__(self):
        self.info_messages = []
        self.error_messages = []

    def showinfo(self, title, message):
        self.info_messages.append((title, message))

    def askyesno(self, title, message):
        return False

    def showerror(self, title, message):
        self.error_messages.append((title, message))


class ExportStateTest(unittest.TestCase):
    def make_app(self):
        app = object.__new__(gui.WeChatExporterGUI)
        app._export_queue = queue.Queue()
        app.is_exporting = True
        app.progress = FakeWidget()
        app.export_btn = FakeWidget()
        app.repair_btn = FakeWidget()
        app.status_label = FakeWidget()
        app.preview_text = FakeWidget()
        return app

    def test_successful_export_stops_progress_and_restores_buttons(self):
        app = self.make_app()
        fake_messagebox = FakeMessageBox()
        original_messagebox = gui.messagebox
        gui.messagebox = fake_messagebox
        try:
            with tempfile.TemporaryDirectory() as tmp:
                Path(tmp, "messages_test.jsonl").write_text("{}", encoding="utf-8")
                app._export_queue.put((True, "导出成功", "", tmp))

                app._poll_export_queue()
        finally:
            gui.messagebox = original_messagebox

        self.assertTrue(app.progress.stopped)
        self.assertTrue(app.progress.hidden)
        self.assertFalse(app.is_exporting)
        self.assertEqual(app.export_btn.options["state"], gui.tk.NORMAL)
        self.assertEqual(app.export_btn.options["text"], "开始导出")
        self.assertEqual(app.repair_btn.options["state"], gui.tk.NORMAL)
        self.assertEqual(app.status_label.options["text"], "导出完成")
        self.assertTrue(fake_messagebox.info_messages)
        self.assertIn("导出完成", "".join(app.preview_text.content))


if __name__ == "__main__":
    unittest.main()
