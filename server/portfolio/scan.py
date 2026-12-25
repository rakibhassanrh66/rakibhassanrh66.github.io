"""Attachment checks: real type, active content, ClamAV on this server, then a VirusTotal fingerprint lookup."""
import hashlib
import io
import re
import socket
import struct
import zipfile

import requests
from django.conf import settings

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


def active_content(name, data):
    ext = name.rsplit(".", 1)[-1].lower()
    found = []
    if ext == "pdf":
        found = [k.decode() for k in (b"/JavaScript", b"/JS", b"/Launch", b"/EmbeddedFile", b"/OpenAction") if k in data]
    elif ext == "docx":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                names = z.namelist()
                if any("vbaProject" in n for n in names):
                    found.append("macros")
                if any("embeddings/" in n for n in names):
                    found.append("embedded objects")
                for n in names:
                    if n.endswith(".rels") and z.getinfo(n).file_size < 2_000_000 and re.search(rb'attachedTemplate"[^>]*TargetMode="External"', z.read(n)):
                        found.append("remote template")
        except zipfile.BadZipFile:
            found.append("damaged archive")
    elif ext == "doc" and b"V\0B\0A\0" in data:
        found.append("macros")
    elif ext == "csv" and re.search(rb'(^|[,;\n"])\s*[=@][A-Za-z(]', data):
        found.append("spreadsheet formulas")
    return found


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
