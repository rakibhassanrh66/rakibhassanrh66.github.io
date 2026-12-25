"""Attachment checks: real type, active content, ClamAV on this server, then a VirusTotal fingerprint lookup."""
import hashlib
import io
import logging
import re
import socket
import struct
import zipfile
import zlib

import requests
from defusedxml import ElementTree
from django.conf import settings

log = logging.getLogger(__name__)

ALLOWED = {
    ".pdf": b"%PDF-", ".docx": b"PK\x03\x04", ".doc": b"\xd0\xcf\x11\xe0", ".png": b"\x89PNG", ".jpg": b"\xff\xd8\xff",
    ".jpeg": b"\xff\xd8\xff", ".csv": None, ".txt": None,
}


def type_problem(name, head):
    """Reason to refuse the upload, or None. Compares the extension with the file's first bytes."""
    ext = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in ALLOWED:
        return "This file type is not accepted."
    magic = ALLOWED[ext]
    if (magic and not head.startswith(magic)) or (magic is None and b"\0" in head):
        return "The file content does not match its extension."
    return None


PDF_RISKS = (b"/JavaScript", b"/JS", b"/Launch", b"/EmbeddedFile", b"/OpenAction", b"/AA", b"/RichMedia", b"/XFA", b"/Encrypt")
MAX_INFLATED = 20 * 1024 * 1024


def pdf_risks(data):
    """Looks through escaped names (/J#53) and compressed object streams, where such entries can hide."""
    plain = lambda b: re.sub(rb"#([0-9A-Fa-f]{2})", lambda m: bytes([int(m[1], 16)]), b)
    parts, budget, found = [plain(data)], MAX_INFLATED, []
    for m in re.finditer(rb"stream\r?\n", data):
        head = plain(data[max(0, m.start() - 600):m.start()]).rsplit(b"obj", 1)[-1]
        if b"/ObjStm" not in head:
            continue
        try:
            out = zlib.decompressobj().decompress(data[m.end():], max(budget, 1))
        except zlib.error:
            found.append("unreadable objects")
            continue
        budget -= len(out)
        if budget <= 0:
            found.append("oversized objects")
            break
        parts.append(plain(out))
    names = [k.decode() for k in PDF_RISKS if any(re.search(re.escape(k) + rb"(?![A-Za-z0-9])", p) for p in parts)]
    return names + sorted(set(found))


def docx_risks(data):
    found = set()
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
            if item.file_size > 2_000_000:
                found.add("oversized links")
                continue
            for rel in ElementTree.fromstring(z.read(item)).iter():
                kind = rel.get("Type", "").rsplit("/", 1)[-1]
                if rel.get("TargetMode", "").lower() == "external" and kind.lower() != "hyperlink":
                    found.add(f"external {kind[:30]}")
    return sorted(found)


def active_content(name, data):
    """Things that can run or load by themselves. A file that cannot be read counts as a warning, never as clean."""
    ext = name.rsplit(".", 1)[-1].lower()
    try:
        if ext == "pdf":
            return pdf_risks(data)
        if ext == "docx":
            return docx_risks(data)
    except Exception as e:  # any parser failure on a stranger's file ends here
        log.warning("Attachment could not be read: %s", type(e).__name__)
        return ["unreadable or password-protected"]
    if ext == "doc" and b"V\0B\0A\0" in data:
        return ["macros"]
    if ext == "csv" and re.search(rb'(^|[,;\t\r\n"])\s*[=@+\-][A-Za-z(@]', data):
        return ["spreadsheet formulas"]
    return []


def clamav(data):
    """Streams the bytes to clamd. Returns 'clean', the signature name, or 'not checked'."""
    if not settings.CLAMAV_HOST:
        return "not checked"
    with socket.create_connection((settings.CLAMAV_HOST, 3310), timeout=60) as s:
        s.sendall(b"zINSTREAM\0")
        for i in range(0, len(data), 65536):
            part = data[i:i + 65536]
            s.sendall(struct.pack("!I", len(part)) + part)
        s.sendall(struct.pack("!I", 0))
        reply = s.recv(4096).decode(errors="replace").strip("\0\n ")
    if reply.endswith("OK"):
        return "clean"
    if reply.endswith("FOUND"):
        return reply.removeprefix("stream: ").removesuffix(" FOUND")
    raise RuntimeError(f"Unexpected ClamAV reply: {reply}")


def virustotal(sha256):
    """Looks up the fingerprint only. The visitor's file is never uploaded, because VirusTotal shares uploads."""
    if not settings.VIRUSTOTAL_KEY:
        return "not checked"
    r = requests.get(f"https://www.virustotal.com/api/v3/files/{sha256}", headers={"x-apikey": settings.VIRUSTOTAL_KEY}, timeout=15)
    if r.status_code == 404:
        return "no record"
    r.raise_for_status()
    stats = r.json()["data"]["attributes"]["last_analysis_stats"]
    bad = stats.get("malicious", 0) + stats.get("suspicious", 0)
    return f"{bad} engines flagged it" if bad else "clean"


def fingerprint(data):
    return hashlib.sha256(data).hexdigest()


def verdict(av, vt, active):
    if av not in ("clean", "not checked") or "flagged" in vt:
        return "dangerous"
    if active:
        return "suspicious"
    return "clean" if "clean" in (av, vt) else "unverified"
