"""Readable plain text shared by article search and public rendering."""
import re
from html.parser import HTMLParser

RICH_TEXT_TAG = re.compile(r'<\/?(?:p|div|h[1-6]|ul|ol|li|blockquote|pre|code|img|video|br|strong|b|em|i|u|s|a|hr|table|thead|tbody|tfoot|tr|th|td|script|iframe|style)\b[^>]*>', re.I)


class PlainContent(HTMLParser):
    """Extract readable text while dropping executable/hidden rich-text contents."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "template", "iframe", "noscript"}:
            self.hidden.append(tag)
        if self.hidden:
            return
        if tag in {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "pre", "blockquote", "table", "thead", "tbody", "tfoot", "tr"}:
            self.parts.append("\n")
        if tag == "img":
            self.parts.append(" " + (dict(attrs).get("alt") or "") + " ")

    def handle_endtag(self, tag):
        if self.hidden and tag == self.hidden[-1]:
            self.hidden.pop()
        elif not self.hidden and tag in {"p", "div", "li", "pre", "blockquote", "table", "thead", "tbody", "tfoot", "tr"}:
            self.parts.append("\n")
        elif not self.hidden and tag in {"th", "td"}:
            self.parts.append("\t")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def plain_content(value: str) -> str:
    # Match the frontend's legacy text detection, preserving literal tags such
    # as <example> and entity spellings in old plain-text/Markdown articles.
    if not RICH_TEXT_TAG.search(value):
        return value.replace('\r\n', '\n').replace('\r', '\n').strip()
    parser = PlainContent()
    parser.feed(value)
    return "\n".join(line.strip() for line in "".join(parser.parts).splitlines() if line.strip())
