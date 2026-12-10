"""HTML -> clean text. One paragraph per line; headings prefixed with '## '."""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

DROP = ["script", "style", "noscript", "svg", "template", "iframe", "form", "button", "nav"]
BLOCKS = ["p", "li", "div", "section", "article", "td", "th", "tr", "dt", "dd",
          "blockquote", "pre", "table", "ul", "ol", "main", "aside", "header", "footer"]
HEADINGS = ["h1", "h2", "h3", "h4", "h5", "h6"]
WS = re.compile(r"[ \t ​\r\f\v]+")


def html_to_text(html: str, drop_footer: bool = True) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(DROP):
        t.decompose()
    if drop_footer:
        for t in soup.find_all("footer"):
            t.decompose()
    # newlines in the HTML source are just whitespace (only <br>/blocks break lines), except in <pre>
    for s in soup.find_all(string=True):
        if "\n" in s and not s.find_parent("pre") and type(s).__name__ == "NavigableString":
            s.replace_with(s.replace("\n", " "))
    for br in soup.find_all("br"):
        br.replace_with("\n")
    for h in soup.find_all(HEADINGS):
        h.insert_before("\n## ")
        h.append("\n")
    for b in soup.find_all(BLOCKS):
        b.insert_before("\n")
        b.append("\n")
    lines = []
    for line in soup.get_text().split("\n"):
        line = WS.sub(" ", line).strip()
        if line and line != "##":
            lines.append(line)
    # merge a bare '## ' marker that ended up on its own line with the next line
    out: list[str] = []
    for i, line in enumerate(lines):
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        # a short capitalised name on its own line, sentence continuing in lowercase on the next one
        name_then_more = len(line.split()) <= 3 and bool(CONTINUES.match(nxt))
        if out and out[-1] == "##":
            out[-1] = "## " + line
        elif (out and not out[-1].startswith("## ") and CONTINUES.match(line)
              and not out[-1].rstrip().endswith((".", "!", "?"))):
            # hard line break (<br>) inside a sentence: rejoin so quotes start at a sentence start
            out[-1] = out[-1] + " " + line
        elif (out and not out[-1].startswith("## ") and DANGLING.search(out[-1])
              and not LIST_END.search(out[-1]) and len(out[-1].split()) >= 8 and line[:1].isupper()
              and (len(line.split()) >= 6 or name_then_more)):
            # sentence broken before a capitalised name ("... you grant" / "Amazon a nonexclusive ...")
            out[-1] = out[-1] + " " + line
        else:
            out.append(line)
    return "\n".join(out)


CONTINUES = re.compile(r"^[a-z(,;]")
# a line ending in a word that cannot end an English sentence
DANGLING = re.compile(r"\b(grant|grants|to|the|a|an|and|or|of|by|for|with|that|you|your|our|is|are|from|in|on"
                      r"|license|licence|gives?|authori[sz]e)$")
# end of a list item ("...; and", "...; or", "and/or"): the next line is a new item, keep it separate
LIST_END = re.compile(r"([;:,]\s*(and|or|and/or)|\band/or|;)$")
