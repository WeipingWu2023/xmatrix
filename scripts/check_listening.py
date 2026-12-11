"""Run: python check_listening.py (stdlib only; creates no persistent files)."""
import json
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path


class Document(HTMLParser):
    def __init__(self):
        super().__init__()
        self.scripts = []
        self.data = ""
        self.in_data = False
        self.attacks = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script":
            self.scripts.append(attrs)
            self.in_data = attrs.get("id") == "lesson-data"
        if tag in {"img", "iframe"} or any(key.startswith("on") for key in attrs):
            self.attacks.append((tag, attrs))

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_data = False

    def handle_data(self, data):
        if self.in_data:
            self.data += data


def main():
    helper = Path(__file__).with_name("make_listening_player.py")
    # Exercise the real CLI and HTML parser, including script-closing attacks and Unicode.
    transcript = "  日本語です。Hola, ¿qué tal?\n</script><img src=x onerror=alert(1)>\u2028\u2029 & < > ' \"\n"
    with tempfile.TemporaryDirectory(prefix="xmatrix-check-") as directory:
        source, target = Path(directory) / "lesson.txt", Path(directory) / "player.html"
        source.write_text(transcript, encoding="utf-8")
        command = [sys.executable, str(helper), str(source), "--lang", "ja-JP", "--output", str(target)]
        subprocess.run(command, check=True, capture_output=True)
        parsed = Document()
        parsed.feed(target.read_text(encoding="utf-8"))
        assert json.loads(parsed.data)["text"] == transcript, "Transcript must survive exactly."
        assert len(parsed.scripts) == 2 and not parsed.attacks, "Transcript must not create executable HTML."
        original = target.read_bytes()
        source.write_text("   \n", encoding="utf-8")
        result = subprocess.run(command, capture_output=True, text=True)
        assert result.returncode != 0 and "empty" in result.stderr.lower()
        assert target.read_bytes() == original, "Invalid input must leave output intact."
        source.write_text("Hello.", encoding="utf-8")
        result = subprocess.run(command[:command.index("--lang") + 1] + ["invalid language", "--output", str(target)], capture_output=True, text=True)
        assert result.returncode != 0 and "BCP-47" in result.stderr
        result = subprocess.run([sys.executable, str(helper), str(source), "--lang", "en-US", "--output", str(source)], capture_output=True, text=True)
        assert result.returncode != 0 and source.read_text(encoding="utf-8") == "Hello."
    print("PASS: transcript round trip, inert HTML/script injection, empty/invalid input, no input overwrite.")


if __name__ == "__main__":
    main()
