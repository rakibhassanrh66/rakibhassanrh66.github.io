"""Finds content that can run or load by itself. Started by scan.py as its own process: python inspect_file.py <type> < file"""
import csv
import io
import json
import logging
import re
import sys
import zipfile

PDF_RISKS = {"/JavaScript", "/JS", "/Launch", "/EmbeddedFile", "/EmbeddedFiles", "/OpenAction", "/AA", "/RichMedia", "/XFA"}
BUDGET = 10 * 1024 * 1024
HEADER = re.compile(rb"[\x00\t\n\x0c\r ]{0,8}([0-9]{1,10})[\x00\t\n\x0c\r ]{1,8}([0-9]{1,5})[\x00\t\n\x0c\r ]{1,8}(?=obj)")
# The keyword that starts an object: after white space, a digit or a comment's end, so "endobj" does not count.
OBJ = re.compile(rb"(?<=[\x00\t\n\x0c\r 0-9])obj")

NAME = re.compile(rb"/([A-Za-z#][A-Za-z0-9#]{0,60})")


def unescape(b):
    return re.sub(rb"#([0-9A-Fa-f]{2})", lambda m: bytes([int(m[1], 16)]), b)


def pdf(data):
    """Walks every object. Anything irregular is reported, because other PDF readers may repair it differently."""
    import pypdf

    class Notes(logging.Handler):
        seen = False

        def emit(self, record):
            Notes.seen = True

    logger = logging.getLogger("pypdf")
    logger.addHandler(Notes())
    logger.propagate = False
    reader = pypdf.PdfReader(io.BytesIO(data), strict=False)
    if reader.is_encrypted:
        return ["password-protected"]
    found, visited, inside = set(), set(), {}
    todo = [(n, g) for g, table in reader.xref.items() for n in table if n] + [(n, 0) for n in reader.xref_objStm if n]
    stack = [reader.trailer]
    while stack or todo:
        if not stack:
            ref = todo.pop()
            if ref in visited:
                continue
            visited.add(ref)
            o = reader.get_object(pypdf.generic.IndirectObject(*ref, reader))
            if o is None or isinstance(o, pypdf.generic.NullObject):
                found.add("irregular structure")
            else:
                stack.append(o)
                # Recognised by its shape too, so a disguised type does not hide a container.
                if isinstance(o, pypdf.generic.StreamObject) and ("/First" in o or ("/Type" in o and o["/Type"] == "/ObjStm")):
                    body, count = o.get_data(), int(o["/N"])
                    head = [int(x) for x in body[:int(o["/First"])].split()]
                    if len(head) != 2 * count:
                        found.add("irregular structure")
                    inside |= {(ref[0], i): number for i, number in enumerate(head[::2])}
                    found |= PDF_RISKS & {"/" + unescape(x).decode("latin-1") for x in NAME.findall(body)}
            continue
        o = stack.pop()
        if isinstance(o, pypdf.generic.IndirectObject):
            todo.append((o.idnum, o.generation))
        elif isinstance(o, dict):
            found |= PDF_RISKS & {str(k) for k in o}
            stack.extend(dict.values(o))
        elif isinstance(o, list):
            stack.extend(list.__iter__(o))
        elif isinstance(o, pypdf.generic.NameObject) and str(o) in PDF_RISKS:
            found.add(str(o))
    # Second look at the raw bytes: unlisted objects, and risky names a lenient reader could still pick up.
    # Strict rule: each object starts exactly where the index says, under its own number, and nothing else in
    # the file starts one. No number is indexed twice, and every member of a compressed container is indexed.
    # PDFs that were edited and saved in place also break it. They get a warning, which is the safe side.
    direct = [(n, g, HEADER.match(data, at)) for g, table in reader.xref.items() for n, at in table.items() if n]
    starts = [m for n, g, m in direct if m and (int(m[1]), int(m[2])) == (n, g)]
    numbers = [n for n, _, _ in direct] + [n for n in reader.xref_objStm if n]
    indexed = {tuple(where): n for n, where in reader.xref_objStm.items() if n}
    if Notes.seen or len(starts) != len(direct) or len(set(numbers)) != len(numbers) or indexed != inside or {m.start() for m in OBJ.finditer(data)} != {m.end() for m in starts}:
        found.add("irregular structure")
    names = {"/" + unescape(n).decode("latin-1") for n in NAME.findall(data)}
    return sorted(found | (names & {"/JavaScript", "/Launch", "/EmbeddedFile", "/EmbeddedFiles", "/RichMedia", "/XFA"}))


def csv_formulas(data):
    text = data.decode("utf-8-sig", errors="replace")
    number = re.compile(r"[+\-]?[0-9][0-9 .,()%/:\-]*")
    # Excel lets the first line choose the separator: sep=X
    if re.match(r"[\s\"'\ufeff\u200b]*sep\s*=", text, re.I):
        return ["chooses its own separator"]
    for delimiter in ",;\t|":
        for row in csv.reader(io.StringIO(text, newline=""), delimiter=delimiter):
            for cell in row:
                cell = cell.lstrip("".join(map(chr, range(33))) + "\x7f\u00a0\u200b\ufeff'\"")
                if cell[:1] in tuple("=@+-\uff1d\uff20\uff0b\uff0d") and not number.fullmatch(cell.rstrip()):
                    return ["spreadsheet formulas"]
    return []


# Word parts that can hold or fetch active content, whatever the part is called.
DOCX_RISKS = {"oleobject", "package", "control", "activexcontrolbinary", "vbaproject", "wordvbadata", "attachedtemplate", "afchunk", "frame", "subdocument"}


def docx(data):
    from defusedxml import ElementTree

    found, budget = set(), BUDGET
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        items = z.infolist()
        if len(items) > 2000:
            return ["too many parts"]
        for item in items:
            name = item.filename.lower()
            if "vbaproject" in name:
                found.add("macros")
            if "embeddings/" in name or "activex/" in name:
                found.add("embedded objects")
            types = name == "[content_types].xml"
            if not types and not name.endswith(".rels"):
                continue
            with z.open(item) as f:
                raw = f.read(budget + 1)
            budget -= len(raw)
            if budget < 0:
                return sorted(found | {"oversized links"})
            if types:
                kinds = " ".join(e.get("ContentType", "") for e in ElementTree.fromstring(raw).iter()).lower()
                found.update(label for word, label in (("oleobject", "embedded objects"), ("activex", "embedded objects"), ("vba", "macros"), ("macroenabled", "macros")) if word in kinds)
                continue
            for rel in ElementTree.fromstring(raw).iter():
                kind = rel.get("Type", "").rsplit("/", 1)[-1]
                outside = rel.get("TargetMode", "").lower() == "external"
                if kind.lower() in DOCX_RISKS or (outside and kind.lower() != "hyperlink"):
                    found.add(f"{'external ' if outside else ''}{kind[:30]}")
    return sorted(found)


def inspect(ext, data):
    if ext == "pdf":
        return pdf(data)
    if ext == "docx":
        return docx(data)
    if ext == "doc" and b"V\0B\0A\0" in data:
        return ["macros"]
    if ext == "csv":
        return csv_formulas(data)
    return []


if __name__ == "__main__":
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 * 1024,) * 2)
        resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
    except ImportError:  # Windows, local testing only
        pass
    print(json.dumps(inspect(sys.argv[1], sys.stdin.buffer.read())))
