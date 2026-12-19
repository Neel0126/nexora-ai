"""Turn a Gmail message body into clean text for review.

HTML is converted with the standard library only. Quoted replies (blockquote or
gmail_quote blocks) are kept but prefixed with ``> `` so the review logic that skips
quoted text still works. Scripts, styles and hidden head content are dropped, and
email text is never executed or fetched (no images or links are followed).
"""

from html import unescape
from html.parser import HTMLParser
import re

MAX_CHARS = 20000
_SKIP = {"script", "style", "head", "title", "noscript", "template"}
_BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "table", "ul", "ol", "hr", "section"}
_INVISIBLE = re.compile("[\u200b\u200c\u200d\u2060\ufeff\u00ad]")
_COMMENTS = re.compile(r"<!--.*?-->|<!\[endif\]-->|<!\[if[^>]*>", re.S)  # Outlook conditional blocks
_LINK_REFS = re.compile(r"<https?://[^>\s]+>")  # plain-text link references such as <https://c.gle/...>
_SIGNATURE_CUT = re.compile(
    r"(?im)^[ \t]*(?:--[ \t]*|sent from my\b.*|get outlook for\b.*|sent via\b.*)\r?$"
)


class _Extractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lines: list[str] = []
        self._buffer: list[str] = []
        self._skip = 0
        self._stack: list[bool] = []  # one entry per open div/blockquote: is it a quote?

    @property
    def _depth(self) -> int:
        return sum(self._stack)

    def _flush(self) -> None:
        text = re.sub(r"[ \t\u00a0]+", " ", "".join(self._buffer)).strip()
        self._buffer = []
        if text:
            self.lines.append("> " * self._depth + text)
        elif self.lines and self.lines[-1] != "":
            self.lines.append("")

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in _SKIP:
            self._skip += 1
            return
        if tag in {"div", "blockquote"}:
            self._flush()
            classes = dict(attrs).get("class") or ""
            self._stack.append(tag == "blockquote" or "gmail_quote" in classes)
        elif tag in _BLOCK:
            self._flush()

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIP:
            self._skip = max(0, self._skip - 1)
            return
        if tag in {"div", "blockquote"}:
            self._flush()
            if self._stack:
                self._stack.pop()
        elif tag in _BLOCK:
            self._flush()

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self._buffer.append(data)

    def close(self) -> None:
        super().close()
        self._flush()


def html_to_text(html: str) -> str:
    parser = _Extractor()
    try:
        parser.feed(html)
        parser.close()
    except Exception:
        return ""
    return "\n".join(parser.lines)


_HTML_TAG = re.compile(
    r"<\s*/?\s*(?:html|head|body|p|div|br|li|ul|ol|table|tr|td|th|span|a|strong|b|em|i|u|h[1-6]|blockquote|hr|img|font|center)\b[^>]*>",
    re.I,
)
_HTML_DOCUMENT = re.compile(r"^\s*(?:<!doctype\s+html|<html\b)", re.I)


def looks_like_html(text: str) -> bool:
    """True for pasted HTML source. Plain text with an address such as <a@b.c> or 'a < b' is not HTML."""
    return bool(_HTML_DOCUMENT.match(text)) or len(_HTML_TAG.findall(text)) >= 2


def prepare_body(text: str) -> str:
    """The text that review reads. Pasted HTML is converted the same way as Gmail messages."""
    if looks_like_html(text):
        converted = clean_body(html_to_text(text))
        if converted:
            return converted
    return text


def clean_body(text: str) -> str:
    """Normalize whitespace and drop signature footers. Quoted lines are kept."""
    text = _INVISIBLE.sub("", unescape(text)).replace("\r\n", "\n").replace("\r", "\n")
    text = _LINK_REFS.sub("", _COMMENTS.sub("", text))
    cut = _SIGNATURE_CUT.search(text)
    if cut and cut.start() > 0:
        text = text[:cut.start()]
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return _drop_repeated_paragraphs(text)[:MAX_CHARS]


def _drop_repeated_paragraphs(text: str) -> str:
    """Notification emails often carry a mobile and a desktop copy of the same paragraphs."""
    seen: set[str] = set()
    kept = []
    for paragraph in re.split(r"\n\s*\n", text):
        key = " ".join(paragraph.split()).lower()
        if len(key) >= 20 and key in seen:
            continue
        seen.add(key)
        kept.append(paragraph.strip())
    return "\n\n".join(part for part in kept if part)
