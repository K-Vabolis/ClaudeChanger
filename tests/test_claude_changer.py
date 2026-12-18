"""Tests for the storage/profile logic. Run: python tests/test_claude_changer.py"""
import importlib.machinery
import importlib.util
import sys
import tempfile
import types
from pathlib import Path

try:
    import tkinter  # noqa: F401
except ImportError:  # headless machine: stub Tk so the logic can still be tested
    for n in ("tkinter", "tkinter.messagebox", "tkinter.simpledialog"):
        sys.modules[n] = types.ModuleType(n)
    sys.modules["tkinter"].messagebox = sys.modules["tkinter.messagebox"]
    sys.modules["tkinter"].simpledialog = sys.modules["tkinter.simpledialog"]

SRC = Path(__file__).resolve().parent.parent / "claude_changer.pyw"
loader = importlib.machinery.SourceFileLoader("claude_changer", str(SRC))
spec = importlib.util.spec_from_loader("claude_changer", loader)
m = importlib.util.module_from_spec(spec)
loader.exec_module(m)


def test_prompts_roundtrip_and_broken_file():
    d = Path(tempfile.mkdtemp()); f = d / "prompts.json"
    assert m.load_prompts(f) == []
    data = [{"id": "1", "title": "A", "text": "hello"}, {"id": "2", "title": "B", "text": "ü"}]
    m.save_prompts(data, f)
    assert m.load_prompts(f) == data
    f.write_text("{bad json")
    try:
        m.load_prompts(f)
        raise AssertionError("should have raised")
    except RuntimeError:
        assert (d / "prompts.broken.json").exists()


def test_titles():
    assert m.make_title("", "first line\nsecond") == "first line"
    assert m.make_title("", "") == "Untitled"
    assert m.make_title("  Mine ", "x") == "Mine"


def test_settings_and_profiles():
    d = Path(tempfile.mkdtemp()); sf = d / "settings.json"
    assert m.load_settings(sf) == {}
    m.save_settings({"default_name": "Main", "profiles": [{"id": "a1", "name": "Work"}]}, sf)
    assert m.load_settings(sf)["default_name"] == "Main"
    assert m.browser_dir({"id": "default", "name": "x"}) is None
    assert m.browser_dir({"id": "ab12", "name": "W"}).endswith("browser")


def test_browser_errors_are_surfaced():
    m.find_browser_exe()  # must not crash
    try:
        m.launch_browser(None, str(Path(tempfile.mkdtemp()) / "b"))
        raise AssertionError("should have raised")
    except RuntimeError:
        pass


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("ALL TESTS PASSED")
