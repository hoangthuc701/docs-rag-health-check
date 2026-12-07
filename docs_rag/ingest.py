"""Turn the Odoo .rst pages into heading-sized chunks with stable ids.

One chunk = one section (any heading level), so a citation points a reader to a
place they can open. The chunk id is `<doc path>#<heading slug>`, e.g.
`accounting/customer_invoices/credit_notes#issue-a-customer-credit-note`.
Ids are what the question set labels as gold sources, so they must not drift:
same input files -> same ids.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "data" / "odoo"
CHUNKS = ROOT / "var" / "chunks.jsonl"

# A section longer than this is split into parts (#slug~2, #slug~3, ...)
MAX_WORDS = 450

ADORN = re.compile(r"^([=\-~^*+#\"'`:.])\1{2,}\s*$")


@dataclass
class Chunk:
    id: str
    doc: str  # e.g. accounting/customer_invoices/credit_notes
    path: list[str]  # heading path, page title first
    text: str  # cleaned text, heading path included at the top
    start: int  # 1-based line range in the .rst file
    end: int

    @property
    def words(self) -> int:
        return len(self.text.split())


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "section"


# --- rst -> plain text --------------------------------------------------------

_ROLE_WITH_TARGET = re.compile(r":(?:ref|doc|download):`([^`<]+?)\s*<[^`>]+>`")
_ROLE_BARE_REF = re.compile(r":(?:ref|doc|download):`([^`]+)`")
_MENU = re.compile(r":menuselection:`([^`]+)`")
_ROLE = re.compile(r":[a-z]+:`([^`]+)`")
_LINK = re.compile(r"`([^`<]+?)\s*<[^`>]+>`_+")


def clean_inline(line: str) -> str:
    line = re.sub(r":icon:`[^`]+`\s*", "", line)
    line = _ROLE_WITH_TARGET.sub(r"\1", line)
    line = _ROLE_BARE_REF.sub(lambda m: m.group(1).rsplit("/", 1)[-1].replace("_", " "), line)
    line = _MENU.sub(lambda m: m.group(1).replace("-->", ">"), line)
    line = _ROLE.sub(r"\1", line)
    line = _LINK.sub(r"\1", line)
    line = re.sub(r"\*\*([^*]+)\*\*", r"\1", line)
    line = re.sub(r"(?<![\w*])\*([^*\s][^*]*)\*(?!\w)", r"\1", line)
    line = re.sub(r"``([^`]+)``", r"\1", line)
    line = re.sub(r"`([^`]+)`", r"\1", line)
    line = line.replace("|", "")  # substitution refs like |VAT|
    return line.rstrip()


_DIRECTIVE = re.compile(r"^(\s*)\.\.\s+([a-z\-]+)::\s*(.*)$")
_DROP_DIRECTIVES = {"image", "figure", "raw", "toctree", "cards", "card", "video", "youtube"}
_LABEL_DIRECTIVES = {"note": "Note", "tip": "Tip", "important": "Important", "warning": "Warning",
                     "example": "Example", "seealso": "See also", "caution": "Caution",
                     "danger": "Danger", "admonition": ""}


def clean_block(lines: list[str]) -> str:
    """Strip markup from a section body; drop images/toctrees, keep admonition text."""
    out: list[str] = []
    skip_indent: int | None = None  # skipping the body of a dropped directive
    for raw in lines:
        if skip_indent is not None:
            if raw.strip() == "" or (len(raw) - len(raw.lstrip())) > skip_indent:
                continue
            skip_indent = None
            out.append("")  # keep the paragraph break the skipped block stood in
        if re.match(r"^\s*\.\.\s+_[^:]+:\s*$", raw) or re.match(r"^\s*\.\.\s+\|", raw):
            continue  # anchors and substitution definitions
        m = _DIRECTIVE.match(raw)
        if m:
            indent, name, arg = len(m.group(1)), m.group(2), m.group(3).strip()
            if name in _DROP_DIRECTIVES:
                skip_indent = indent
                continue
            label = _LABEL_DIRECTIVES.get(name)
            head = (f"{label}: " if label else "") + clean_inline(arg) if (label or arg) else ""
            if head.strip():
                out.append(head.strip())
            continue
        s = raw.strip()
        if re.match(r"^:[a-z\-]+:", s) and not re.match(r"^:(guilabel|menuselection|ref|doc):", s):
            continue  # directive options such as :alt: or :class:
        if s.startswith("..") and not s.startswith("..."):
            continue  # comments
        out.append(s)
    # roles such as :menuselection:`A --> B` can wrap across lines, so clean the joined text
    text = clean_inline("\n".join(out))
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


# --- sections ------------------------------------------------------------------

def find_headings(lines: list[str]) -> list[tuple[int, str, str]]:
    """(line index of the title, adornment style, title) for every rst heading."""
    heads = []
    i = 0
    while i < len(lines) - 1:
        title, under = lines[i].rstrip(), lines[i + 1].rstrip()
        over = lines[i - 1].rstrip() if i > 0 else ""
        if title.strip() and not ADORN.match(title) and ADORN.match(under) \
                and len(under) >= len(title.strip()) and not title.startswith(" "):
            style = ("o" if ADORN.match(over) and over[0] == under[0] else "u") + under[0]
            heads.append((i, style, clean_inline(title.strip())))
            i += 2
            continue
        i += 1
    return heads


def split_words(text: str, limit: int) -> list[str]:
    """Split on blank lines into parts of at most ~limit words."""
    parts, cur = [], []
    for para in text.split("\n\n"):
        if cur and len(" ".join(cur).split()) + len(para.split()) > limit:
            parts.append("\n\n".join(cur))
            cur = []
        cur.append(para)
    if cur:
        parts.append("\n\n".join(cur))
    return parts


def chunk_file(path: Path) -> list[Chunk]:
    doc = path.relative_to(DOCS).with_suffix("").as_posix()
    lines = path.read_text(encoding="utf-8").splitlines()
    heads = find_headings(lines)
    if not heads:
        return []
    levels: list[str] = []  # rst levels = order in which adornment styles first appear
    stack: list[str] = []
    chunks: list[Chunk] = []
    seen: dict[str, int] = {}
    for n, (i, style, title) in enumerate(heads):
        if style not in levels:
            levels.append(style)
        lvl = levels.index(style)
        stack = stack[:lvl] + [title]
        body_start = i + 2
        body_end = heads[n + 1][0] - (1 if heads[n + 1][1][0] == "o" else 0) if n + 1 < len(heads) else len(lines)
        body = clean_block(lines[body_start:body_end])
        if not body:
            continue  # heading directly followed by a sub-heading
        base = doc if lvl == 0 and n == 0 else f"{doc}#{slug(title)}"
        if base in seen:
            seen[base] += 1
            base = f"{base}-{seen[base]}"
        else:
            seen[base] = 1
        parts = split_words(body, MAX_WORDS)
        for k, part in enumerate(parts):
            cid = base if k == 0 else f"{base}~{k + 1}"
            text = " > ".join(stack) + "\n\n" + part
            chunks.append(Chunk(cid, doc, list(stack), text, i + 1, body_end))
    return chunks


def build() -> list[Chunk]:
    chunks: list[Chunk] = []
    for p in sorted(DOCS.rglob("*.rst")):
        chunks.extend(chunk_file(p))
    ids = [c.id for c in chunks]
    assert len(ids) == len(set(ids)), "duplicate chunk ids"
    return chunks


def save(chunks: list[Chunk]) -> Path:
    CHUNKS.parent.mkdir(parents=True, exist_ok=True)
    with CHUNKS.open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(asdict(c), ensure_ascii=False) + "\n")
    return CHUNKS


def load() -> list[Chunk]:
    if not CHUNKS.exists():
        save(build())
    with CHUNKS.open(encoding="utf-8") as f:
        return [Chunk(**json.loads(line)) for line in f]
