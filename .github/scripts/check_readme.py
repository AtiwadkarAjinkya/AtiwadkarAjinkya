#!/usr/bin/env python3

import argparse
import os
import re
import subprocess
import sys
from html import unescape
from pathlib import Path
from urllib.parse import urlsplit


ALT_EXCEPTIONS = {
    "k8s": "kubernetes",
    "prometheusio": "prometheus",
}

CATEGORY_ICONS = {
    "Skills.gif",
    "cloud.gif",
    "containers.gif",
    "gears.gif",
    "iac.gif",
    "tools.gif",
    "code.gif",
    "os.gif",
}


def repository_root() -> Path:
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        check=True,
        capture_output=True,
        text=True,
    )
    return Path(result.stdout.strip())


def tracked_files(root: Path) -> set[str]:
    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"],
        check=True,
        capture_output=True,
    )
    return {
        os.fsdecode(item).replace("\\", "/")
        for item in result.stdout.split(b"\0")
        if item
    }


def line_number(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def strip_html_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", lambda match: "\n" * match.group(0).count("\n"), text, flags=re.DOTALL)


def is_local_path(src: str) -> bool:
    src = unescape(src).strip()
    if not src or src.startswith(("data:", "//")):
        return False
    parts = urlsplit(src)
    return parts.scheme == ""


def normalized_local_path(src: str) -> str:
    src = unescape(src).strip()
    path = urlsplit(src).path
    if path.startswith("./"):
        path = path[2:]
    if path.startswith("/"):
        path = path.lstrip("/")
    return path.replace("\\", "/")


def parse_attributes(tag: str) -> tuple[dict[str, str], list[str]]:
    attributes: dict[str, str] = {}
    problems: list[str] = []
    index = re.match(r"<\s*img\b", tag, flags=re.I)
    position = index.end() if index else 0

    while position < len(tag):
        while position < len(tag) and (tag[position].isspace() or tag[position] in "/>"):
            position += 1
        if position >= len(tag):
            break

        name_match = re.match(r"[^\s=/>]+", tag[position:])
        if not name_match:
            position += 1
            continue
        name = name_match.group(0).lower()
        position += len(name_match.group(0))
        while position < len(tag) and tag[position].isspace():
            position += 1

        if position >= len(tag) or tag[position] != "=":
            attributes.setdefault(name, "")
            continue

        position += 1
        while position < len(tag) and tag[position].isspace():
            position += 1
        if position >= len(tag):
            problems.append("unclosed attribute quote")
            break

        quote = tag[position] if tag[position] in "\"'" else None
        if quote is None:
            value_match = re.match(r"[^\s>]+", tag[position:])
            value = value_match.group(0) if value_match else ""
            if value.endswith("/") and position + len(value) < len(tag) and tag[position + len(value):].startswith(">"):
                value = value[:-1]
            if "\"" in value or "'" in value:
                problems.append("malformed attribute quote")
            position += len(value)
            attributes[name] = unescape(value)
            continue

        position += 1
        end = tag.find(quote, position)
        if end == -1:
            problems.append("unclosed attribute quote")
            attributes[name] = unescape(tag[position:])
            break

        value = tag[position:end]
        attributes[name] = unescape(value)
        position = end + 1

        if position < len(tag) and not tag[position].isspace() and tag[position] not in "/>":
            problems.append("malformed attribute quote")
            break

    return attributes, problems


def iter_img_tags(text: str):
    search_position = 0
    while True:
        match = re.search(r"<\s*img\b", text[search_position:], flags=re.I)
        if not match:
            return

        start = search_position + match.start()
        line = line_number(text, start)
        position = search_position + match.end()
        quote = None
        malformed = False

        while position < len(text):
            char = text[position]

            if quote is not None:
                if char == quote:
                    quote = None
                    position += 1
                    if (
                        position < len(text)
                        and not text[position].isspace()
                        and text[position] not in "/>"
                        and text[position] != "<"
                    ):
                        malformed = True
                    continue
                if char in "\r\n":
                    if not malformed:
                        malformed = True
                    yield start, None, line, "malformed", position + 1
                    search_position = position + 1
                    break
                position += 1
                continue

            if char == ">":
                yield start, text[start:position + 1], line, "malformed" if malformed else None, position + 1
                search_position = position + 1
                break

            if char == "<":
                if malformed:
                    yield start, None, line, "malformed", position
                    search_position = position
                else:
                    yield start, None, line, "unclosed", position
                    search_position = position
                break

            if char in "\"'" :
                previous = position - 1
                while previous >= start and text[previous].isspace():
                    previous -= 1
                if previous >= start and text[previous] == "=":
                    quote = char
                else:
                    malformed = True
            position += 1
        else:
            if quote is not None or malformed:
                yield start, None, line, "malformed", len(text)
            else:
                yield start, None, line, "unclosed", len(text)
            return


def main() -> int:
    parser = argparse.ArgumentParser(description="Check README local images, alt text, and HTML quotes")
    parser.add_argument("readme", nargs="?", default="README.md")
    args = parser.parse_args()

    root = repository_root()
    readme = Path(args.readme)
    if not readme.is_absolute():
        readme = root / readme
    text = readme.read_text(encoding="utf-8")
    visible_text = strip_html_comments(text)
    tracked = tracked_files(root)
    lowercase_tracked: dict[str, list[str]] = {}
    for tracked_path in tracked:
        lowercase_tracked.setdefault(tracked_path.lower(), []).append(tracked_path)

    failures: list[str] = []
    warnings: list[str] = []

    def check_local_path(src: str, line: int) -> None:
        path = normalized_local_path(src)
        if not path:
            return
        if path in tracked:
            return
        exact_case_matches = lowercase_tracked.get(path.lower(), [])
        if exact_case_matches:
            expected = ", ".join(sorted(exact_case_matches))
            failures.append(
                f"{readme.name}:{line}: error: local image path differs only in letter case: "
                f"{path} (expected {expected})"
            )
        else:
            failures.append(
                f"{readme.name}:{line}: error: local image path does not exist in tracked files: {path}"
            )

    table_ranges = [
        (match.start(), match.end())
        for match in re.finditer(r"<table\b[^>]*>.*?</table\s*>", visible_text, flags=re.I | re.DOTALL)
    ]

    for match_start, tag, line, tag_problem, _resume in iter_img_tags(visible_text):
        if tag_problem:
            if tag_problem == "unclosed":
                failures.append(f"{readme.name}:{line}: error: unclosed img tag")
            else:
                failures.append(f"{readme.name}:{line}: error: malformed or unclosed attribute quote")
            continue

        attributes, quote_problems = parse_attributes(tag)
        if quote_problems:
            for problem in quote_problems:
                failures.append(f"{readme.name}:{line}: error: malformed or unclosed attribute quote")
            continue

        src = attributes.get("src")
        if src and is_local_path(src):
            check_local_path(src, line)

            alt = attributes.get("alt")
            inside_table = any(start <= match_start < end for start, end in table_ranges)
            src_name = Path(normalized_local_path(src)).name

            if not alt:
                if inside_table and src_name not in CATEGORY_ICONS:
                    failures.append(
                        f"{readme.name}:{line}: error: local tool logo has no alt text: {normalized_local_path(src)}"
                    )
                else:
                    warnings.append(
                        f"{readme.name}:{line}: warning: local image has no alt text: {normalized_local_path(src)}"
                    )

            if alt and inside_table and src_name not in CATEGORY_ICONS:
                stem = Path(normalized_local_path(src)).stem.lower()
                expected_alt = ALT_EXCEPTIONS.get(stem, stem)
                if alt != expected_alt:
                    failures.append(
                        f"{readme.name}:{line}: error: wrong alt text for {normalized_local_path(src)}: "
                        f"expected '{expected_alt}', found '{alt}'"
                    )

    markdown_image = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)")
    for match in markdown_image.finditer(visible_text):
        alt, src = match.group(1), match.group(2)
        if is_local_path(src):
            line = line_number(visible_text, match.start())
            check_local_path(src, line)
            if not alt:
                warnings.append(
                    f"{readme.name}:{line}: warning: local image has no alt text: {normalized_local_path(src)}"
                )

    for warning in warnings:
        print(warning)
    for failure in failures:
        print(failure, file=sys.stderr)

    if failures:
        print(f"{len(failures)} error(s), {len(warnings)} warning(s)", file=sys.stderr)
        return 1
    print(f"README check passed: 0 errors, {len(warnings)} warning(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
