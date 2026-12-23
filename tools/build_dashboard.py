"""Assemble le tableau de bord avec ses données de démo : dashboard/index.html (dépôt), docs/index.html
(GitHub Pages) et build/artifact.html (publication en ligne)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    app = (ROOT / "dashboard" / "app.html").read_text(encoding="utf-8")
    data = (ROOT / "build" / "demo.json").read_text(encoding="utf-8")
    page = app.replace("/*DEMO_DATA*/null", data)
    (ROOT / "build" / "artifact.html").write_text(page, encoding="utf-8")
    full = ("<!doctype html>\n<html lang=\"fr\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1, viewport-fit=cover\">\n"
            + page.replace("<div class=\"wrap\">", "</head>\n<body>\n<div class=\"wrap\">", 1) + "\n</body>\n</html>\n")
    (ROOT / "dashboard" / "index.html").write_text(full, encoding="utf-8")
    (ROOT / "docs" / "index.html").write_text(full, encoding="utf-8")      # démo en ligne via GitHub Pages
    print(f"dashboard/index.html : {len(full) // 1024} Ko")


if __name__ == "__main__":
    main()
