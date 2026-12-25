"""Finds content that can run or load by itself. Started by scan.py as its own process: python inspect_file.py <type> < file"""
import io
import json
import re
import sys
import zipfile

PDF_RISKS = {"/JavaScript", "/JS", "/Launch", "/EmbeddedFile", "/EmbeddedFiles", "/OpenAction", "/AA", "/RichMedia", "/XFA"}
BUDGET = 10 * 1024 * 1024


def pdf(data):
    import pypdf

    reader = pypdf.PdfReader(io.BytesIO(data), strict=False)
    if reader.is_encrypted:
        return ["password-protected"]
    found = set()
    stack = [reader.trailer]
    ids = {(n, g) for g, table in reader.xref.items() for n in table} | {(n, 0) for n in reader.xref_objStm}
    for n, g in ids:
        if n:
            stack.append(reader.get_object(pypdf.generic.IndirectObject(n, g, reader)))
    while stack:
        o = stack.pop()
        if isinstance(o, dict):
            found |= PDF_RISKS & {str(k) for k in o}
            stack.extend(dict.values(o))  # raw values: links are already listed above
        elif isinstance(o, list):
            stack.extend(list.__iter__(o))
        elif isinstance(o, pypdf.generic.NameObject) and str(o) in PDF_RISKS:
            found.add(str(o))
    return sorted(found)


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
            if not name.endswith(".rels"):
                continue
            with z.open(item) as f:
                raw = f.read(budget + 1)
            budget -= len(raw)
            if budget < 0:
                return sorted(found | {"oversized links"})
            for rel in ElementTree.fromstring(raw).iter():
                kind = rel.get("Type", "").rsplit("/", 1)[-1]
                if rel.get("TargetMode", "").lower() == "external" and kind.lower() != "hyperlink":
                    found.add(f"external {kind[:30]}")
    return sorted(found)


def inspect(ext, data):
    if ext == "pdf":
        return pdf(data)
    if ext == "docx":
        return docx(data)
    if ext == "doc" and b"V\0B\0A\0" in data:
        return ["macros"]
    if ext == "csv" and re.search(rb'(?:^|[,;\t\r\n"])[ ]{0,16}[=@+\-][A-Za-z(@]', data):
        return ["spreadsheet formulas"]
    return []


if __name__ == "__main__":
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 * 1024,) * 2)
        resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
    except ImportError:  # Windows, local testing only
        pass
    print(json.dumps(inspect(sys.argv[1], sys.stdin.buffer.read())))
