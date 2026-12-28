"""Check public documentation, website links and metadata without loading voice data."""

from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
WEBSITE = ROOT / "website"


class WebsiteLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if "id" in values:
            self.ids.add(values["id"])
        for key in ("href", "src"):
            if key in values:
                self.links.append(values[key])


def check():
    errors = []
    documents = [ROOT / "README.md", ROOT / "STUDIO.md", ROOT / "CONTRIBUTING.md", ROOT / "archive/README.md"]
    documents += sorted((ROOT / "docs").glob("*.md"))
    documents += [WEBSITE / "README.md"]
    for file in documents:
        if file.name == "LEGACY_README.md":
            continue  # Historical evidence, deliberately preserved verbatim.
        content = re.sub(r"```.*?```", "", file.read_text(encoding="utf-8"), flags=re.S)
        for target in re.findall(r"\[[^\]]*\]\(([^\s)]+)(?:\s+[^)]*)?\)", content):
            parsed = urlsplit(target.strip("<>"))
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            path = (file.parent / unquote(parsed.path)).resolve()
            if (not path.is_relative_to(ROOT) or not path.exists()
                    or path.relative_to(ROOT).parts[:1] in {("private",), ("output",), ("dataset",)}):
                errors.append(f"{file.relative_to(ROOT)}: missing local link {target}")

    for name in ("index.html", "setup.html"):
        check_page(name, errors)

    metadata = json.loads((ROOT / ".github/repository.json").read_text(encoding="utf-8"))
    topics = metadata.get("topics", [])
    if not metadata.get("description") or len(metadata["description"]) > 350:
        errors.append("repository.json: description must contain 1–350 characters")
    if not 1 <= len(topics) <= 20 or len(set(topics)) != len(topics):
        errors.append("repository.json: topics must contain 1–20 unique entries")
    for topic in topics:
        if not isinstance(topic, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,49}", topic):
            errors.append(f"repository.json: invalid topic {topic!r}")

    for error in errors:
        print(error)
    if errors:
        print(f"Repository checks failed: {len(errors)} finding(s).")
        return 1
    print(f"Repository checks passed: {len(documents) - 1} documents, website assets/anchors and metadata.")
    return 0


def check_page(name, errors):
    page = WebsiteLinks()
    page.feed((WEBSITE / name).read_text(encoding="utf-8"))
    for target in page.links:
        parsed = urlsplit(target)
        if parsed.scheme or parsed.netloc:
            continue
        if not parsed.path:
            if parsed.fragment and parsed.fragment not in page.ids:
                errors.append(f"website/{name}: missing anchor {target}")
            continue
        base = WEBSITE / "dist"
        path = (base / unquote(parsed.path)).resolve()
        if parsed.path.endswith("/"):
            path = path / "index.html"
        if not path.is_relative_to(base) or not path.is_file():
            errors.append(f"website/{name}: missing public asset {target}")


if __name__ == "__main__":
    raise SystemExit(check())
