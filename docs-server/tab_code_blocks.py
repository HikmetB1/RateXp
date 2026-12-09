"""MkDocs hook: show the blocks after a `<!-- tabs -->` line as one box with tabs.

GitHub cannot show tabs, so a page writes each tab as a bold label line ("**Claude Code:**")
and its own block - a code block, or one paragraph or list - and puts `<!-- tabs -->`, which
GitHub hides, on the line above the first label. On the site the labelled blocks become one
box: the title bar of the open tab (code only), a row of tabs under it, and the block of the
open tab. theme/ratexp.css draws the box; the tabs are radio buttons, so they work without
JavaScript, and Material's copy button copies the open tab only.

A tab that holds more than one block - numbered steps with their own code blocks and tabs -
starts with `<!-- tab -->` above its bold label line instead, and `<!-- /tabs -->` follows
the last tab. On the site those tabs become one box too, with each tab's blocks under the
labels.
"""

from __future__ import annotations

import itertools
import re

from mkdocs.config.defaults import MkDocsConfig
from mkdocs.exceptions import PluginError
from mkdocs.structure.files import Files
from mkdocs.structure.pages import Page

MARKER = "<!-- tabs -->"
# One tab as rendered: the bold label line, then either pymdownx.highlight's box - its title
# bar (when the block has one) and the code - or one paragraph or list, for a tab whose text
# is a click in the Cursor CLI's menu rather than a command.
TAB = re.compile(
    r"\s*<p><strong>(?P<label>[^<]+):</strong></p>\s*"
    r'(?:<div class="(?P<box_class>[^"]*\bhighlight\b[^"]*)">'
    r'(?P<title><span class="filename">[^<]*</span>)?(?P<code><pre>.*?</pre>)</div>'
    r"|(?P<steps><(?:ol|ul)>.*?</(?:ol|ul)>|<p>.*?</p>))",
    re.S,
)
# Tabs of whole blocks: `<!-- tab -->` above each label line, `<!-- /tabs -->` after the last.
BLOCK_TAB = "<!-- tab -->"
BLOCK_TABS = re.compile(r"<!-- tab -->(?P<tabs>.*?)<!-- /tabs -->", re.S)
BLOCK_TAB_LABEL = re.compile(r"\s*<p><strong>(?P<label>[^<]+):</strong></p>")
LANGUAGE = re.compile(r"\blanguage-\S+")


def title_bar(tab: re.Match) -> str:
    """The title bar of a code tab, with the language class of the tab's code, so the
    stylesheet picks the icon of the tab; empty for a tab without a title bar."""
    if not tab["title"]:
        return ""
    language = LANGUAGE.search(tab["box_class"])
    if not language:
        return tab["title"]
    return tab["title"].replace('class="filename"', f'class="filename {language[0]}"', 1)


def make_tabbed_box(tabs: list[re.Match], group: int) -> str:
    """One box holding every tab; tab 1 is open. Each radio button sits right before its
    label, its block and its title bar, so the stylesheet can show the open one with
    `:checked +` alone. The box has no language class: each title bar has its own."""
    parts = ['<div class="highlight code-tabs">']
    for number, tab in enumerate(tabs, 1):
        tab_id = f"code-tabs-{group}-{number}"
        checked = " checked" if number == 1 else ""
        body = tab["code"] if tab["code"] else tab["steps"]
        parts += [
            f'<input type="radio" name="code-tabs-{group}" id="{tab_id}"{checked}>',
            f'<label for="{tab_id}">{tab["label"]}</label>',
            body,
            title_bar(tab),
        ]
    return "".join([*parts, "</div>"])


def make_block_tabbed_box(match: re.Match, group: int, page: Page) -> str:
    """One box holding the tabs between `<!-- tab -->` and `<!-- /tabs -->`; tab 1 is open.
    Each tab's blocks sit in one div, right after the tab's radio button and label."""
    tabs = match["tabs"].split(BLOCK_TAB)
    labels = [BLOCK_TAB_LABEL.match(tab) for tab in tabs]
    if len(tabs) < 2 or not all(labels):
        raise PluginError(
            f"{page.file.src_uri}: each {BLOCK_TAB} must stand right above a bold label line "
            "such as **Claude Code:**, with two or more tabs before <!-- /tabs -->"
        )
    parts = ['<div class="code-tabs block-tabs">']
    for number, (tab, label) in enumerate(zip(tabs, labels, strict=True), 1):
        tab_id = f"block-tabs-{group}-{number}"
        checked = " checked" if number == 1 else ""
        parts += [
            f'<input type="radio" name="block-tabs-{group}" id="{tab_id}"{checked}>',
            f'<label for="{tab_id}">{label["label"]}</label>',
            f'<div class="block-tab">{tab[label.end() :]}</div>',
        ]
    return "".join([*parts, "</div>"])


def make_code_tabbed_boxes(html: str, page: Page) -> str:
    """`html` with the labelled blocks after each `<!-- tabs -->` line as one box."""
    before, *groups = html.split(MARKER)
    out = [before]
    for group, text in enumerate(groups, 1):
        tabs, end = [], 0
        while match := TAB.match(text, end):
            tabs.append(match)
            end = match.end()
        if len(tabs) < 2:
            raise PluginError(
                f"{page.file.src_uri}: {MARKER} must stand right above two or more code "
                "blocks, paragraphs or lists, each after a bold label line such as "
                "**Claude Code:**"
            )
        out += [make_tabbed_box(tabs, group), text[end:]]
    return "".join(out)


def on_page_content(html: str, page: Page, config: MkDocsConfig, files: Files) -> str:
    # The `<!-- tabs -->` boxes first: they can sit inside a tab of a block tabs box.
    html = make_code_tabbed_boxes(html, page)
    groups = itertools.count(1)
    html = BLOCK_TABS.sub(lambda match: make_block_tabbed_box(match, next(groups), page), html)
    if BLOCK_TAB in html:
        raise PluginError(f"{page.file.src_uri}: a {BLOCK_TAB} line has no <!-- /tabs --> after it")
    return html
