"""Copy the "Agent developers" quick start of the root README.md into the README of each package.

The quick start lives once, in the root README, between <!-- shared:start sdk-quick-start -->
and <!-- shared:end sdk-quick-start -->. Each of its code blocks for one language sits under a
**Python:** or a **TypeScript:** tab label. PyPI and npm show a package's README.md as it is,
with no includes, so each package README holds a copy of the quick start between
<!-- quick-start:start --> and <!-- quick-start:end -->: the text, and the code blocks and the
list items (like "- **Python:** ...") of its own language, without the heading and without
those of the other languages. Relative links
point to the repo on GitHub. This script writes that copy.

    python3 core/sdk/base/copy_readme_quick_start.py           # write the copies
    python3 core/sdk/base/copy_readme_quick_start.py --check   # fail when a copy is stale

npm's prepack and .github/workflows/publish-sdk.yml run it before each package is built, and
.github/workflows/ci.yml runs it with --check. Standard library only, Python 3.9 or later.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SDK = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "README.md"
REPO = "https://github.com/HikmetB1/RateXp"
SECTION = re.compile(
    r"^<!-- shared:start sdk-quick-start -->\n(.*?)^<!-- shared:end sdk-quick-start -->$",
    re.M | re.S,
)
# The README of each package, by the tab label of its code blocks in the quick start.
TARGETS = {
    "Python": SDK / "python" / "README.md",
    "TypeScript": SDK / "typescript" / "README.md",
}
TAB_LABEL = re.compile(r"^[ ]*\*\*(?P<label>[^*]+):\*\*[ ]*$")
# A list item for one language, for example "  - **Python:** `post_comment`".
LANGUAGE_ITEM = re.compile(r"^[ ]*- \*\*(?P<label>[^*]+):\*\* ")
TABS = re.compile(r"^[ ]*<!-- tabs -->[ ]*$")
FENCE = re.compile(r"^[ ]*```")
HEADING = re.compile(r"^#{1,6} ")
# A relative link target: no scheme, not root-absolute.
RELATIVE_LINK = re.compile(r"\]\((?![a-z]+:|/)(?:\./)?([^)#\s]*)(#[^)\s]*)?\)")
COPY = re.compile(
    r"(^<!-- quick-start:start[^\n]*-->\n)(.*?)(^<!-- quick-start:end -->$)", re.M | re.S
)


def _absolute(match: re.Match) -> str:
    path, anchor = match[1], match[2] or ""
    return f"]({REPO}/blob/main/{path}{anchor})" if path else f"]({REPO}{anchor})"


def quick_start_for(readme: str, label: str) -> str:
    """The quick start, with only the code blocks and the list items of `label`, and links
    made absolute."""
    section = SECTION.search(readme)
    if not section:
        raise SystemExit(f"{SOURCE}: no <!-- shared:start sdk-quick-start --> section")
    kept: list[str] = []
    skipping = in_code = False  # skipping: inside the tab of another language
    for line in section[1].splitlines():
        if FENCE.match(line):
            in_code = not in_code
            if skipping:
                skipping = in_code  # the closing fence ends the other language's block
                continue
        elif skipping or (not in_code and (TABS.match(line) or HEADING.match(line))):
            continue
        elif not in_code and (tab := TAB_LABEL.match(line)):
            skipping = tab["label"] != label
            continue
        elif not in_code and (item := LANGUAGE_ITEM.match(line)):
            if item["label"] in TARGETS and item["label"] != label:
                continue
        if not in_code:
            line = RELATIVE_LINK.sub(_absolute, line)
        kept.append(line.rstrip())
    # One blank line where a removed tab or heading left several.
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip("\n")
    if "```" not in text:
        raise SystemExit(f"{SOURCE}: the SDK quick start has no **{label}:** code block")
    return text + "\n"


def with_copy(package_readme: str, copy: str, target: Path) -> str:
    """`package_readme` with `copy` between its quick-start:start and quick-start:end lines."""
    if len(COPY.findall(package_readme)) != 1:
        raise SystemExit(
            f"{target}: needs one <!-- quick-start:start --> ... <!-- quick-start:end -->"
        )
    return COPY.sub(lambda m: m[1] + copy + m[3], package_readme)


def main(check: bool) -> int:
    readme = SOURCE.read_text(encoding="utf-8")
    stale = []
    for label, target in TARGETS.items():
        text = target.read_text(encoding="utf-8")
        copied = with_copy(text, quick_start_for(readme, label), target)
        if copied == text:
            continue
        stale.append(target)
        if not check:
            target.write_text(copied, encoding="utf-8")
    if check and stale:
        names = ", ".join(str(path.relative_to(ROOT)) for path in stale)
        print(
            f"{names}: the copy of the SDK quick start differs from README.md. Run: "
            "python3 core/sdk/base/copy_readme_quick_start.py",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(check="--check" in sys.argv[1:]))
