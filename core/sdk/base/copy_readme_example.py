"""Copy the SDK's code example from the root README.md into the README of each package.

The example lives once, in the "Agent developers" quick start of the root README (between
<!-- shared:start sdk-quick-start --> and <!-- shared:end sdk-quick-start -->). PyPI and npm
show a package's README.md as it is, with no includes, so each package README holds a copy
between <!-- example:start --> and <!-- example:end -->. This script writes that copy.

    python3 core/sdk/base/copy_readme_example.py           # write the copies
    python3 core/sdk/base/copy_readme_example.py --check   # fail when a copy is stale

npm's prepack and .github/workflows/publish-sdk.yml run it before each package is built, and
.github/workflows/ci.yml runs it with --check. Standard library only, Python 3.9 or later.
"""

from __future__ import annotations

import re
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SDK = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "README.md"
SECTION = re.compile(
    r"^<!-- shared:start sdk-quick-start -->$(.*?)^<!-- shared:end sdk-quick-start -->$",
    re.M | re.S,
)
# The README of each package, by the language of its code block in the quick start.
TARGETS = {
    "python": SDK / "python" / "README.md",
    "typescript": SDK / "typescript" / "README.md",
}
COPY = re.compile(r"(^<!-- example:start[^\n]*-->\n)(.*?)(^<!-- example:end -->$)", re.M | re.S)


def example_in_readme(readme: str, language: str) -> str:
    """The one ```<language> block of the root README's SDK quick start, dedented."""
    section = SECTION.search(readme)
    if not section:
        raise SystemExit(f"{SOURCE}: no <!-- shared:start sdk-quick-start --> section")
    blocks = re.findall(rf"^([ ]*)```{language}\n(.*?)^\1```$", section[1], re.M | re.S)
    if len(blocks) != 1:
        raise SystemExit(
            f"{SOURCE}: the SDK quick start needs exactly one ```{language} block, "
            f"has {len(blocks)}"
        )
    _indent, code = blocks[0]
    return f"```{language}\n{textwrap.dedent(code)}```\n"


def with_example(package_readme: str, example: str, target: Path) -> str:
    """`package_readme` with `example` between its example:start and example:end lines."""
    if len(COPY.findall(package_readme)) != 1:
        raise SystemExit(f"{target}: needs one <!-- example:start --> ... <!-- example:end -->")
    return COPY.sub(lambda m: m[1] + example + m[3], package_readme)


def main(check: bool) -> int:
    readme = SOURCE.read_text(encoding="utf-8")
    stale = []
    for language, target in TARGETS.items():
        text = target.read_text(encoding="utf-8")
        copied = with_example(text, example_in_readme(readme, language), target)
        if copied == text:
            continue
        stale.append(target)
        if not check:
            target.write_text(copied, encoding="utf-8")
    if check and stale:
        names = ", ".join(str(path.relative_to(ROOT)) for path in stale)
        print(
            f"{names}: the SDK example differs from README.md. Run: "
            "python3 core/sdk/base/copy_readme_example.py",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(check="--check" in sys.argv[1:]))
