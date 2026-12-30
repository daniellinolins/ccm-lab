"""Local document ingestion; no network, embeddings or LLM."""
import argparse
from dataclasses import dataclass
from datetime import date
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import re
import sys
import unicodedata

CHUNK_SIZE = 1200
OVERLAP = 150
CHUNKER_VERSION = "chars-1200-overlap-150-v1"
SCOPES = {"FAR", "MCDT", "CRD", "TER", "DIA", "CCI", "ALL", "TEST"}


@dataclass(frozen=True)
class Fragment:
    ordinal: int
    page: int | None
    section: str | None
    unit_number: int
    char_start: int
    char_end: int
    content: str


def normalize(text):
    """Preserve line breaks and punctuation; offsets refer to normalized text."""
    text = unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n"))
    text = text.replace("\x00", "").replace("\u00a0", " ")
    return "\n".join(line.rstrip() for line in text.split("\n")).strip()


def split_text(text, size=CHUNK_SIZE, overlap=OVERLAP):
    if not 0 <= overlap < size:
        raise ValueError("Expected 0 <= overlap < size")
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            # Prefer a whitespace boundary, without reducing a chunk to a tiny piece.
            boundary = max(text.rfind(c, start + max(size // 2, overlap + 1), end)
                           for c in ("\n", " ", "\t"))
            if boundary > start + overlap:
                end = boundary + 1
        if text[start:end].strip():
            yield start, end, text[start:end]
        if end == len(text):
            break
        start = end - overlap


def markdown_units(text):
    """Separate Markdown by level 2–6 headings; preserve heading and preamble."""
    heading = re.compile(r"^(#{2,6})[ \t]+(.+?)\s*$", re.MULTILINE)
    matches = list(heading.finditer(text))
    if not matches:
        yield "Documento", normalize(text)
        return
    preamble = normalize(text[:matches[0].start()])
    if preamble:
        yield "Cabeçalho", preamble
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        yield match.group(2).strip(), normalize(text[match.start():end])


def load_manifest(root, profile="full"):
    if profile not in {"synthetic", "full"}:
        raise ValueError("Invalid ingestion profile")
    manifests = [("manifest.json", "synthetic")]
    if profile == "full":
        manifests.append(("manifest_historical.json", "historical"))
    entries = []
    seen = set()
    for filename, expected_type in manifests:
        manifest = json.loads((root / "docs" / filename).read_text(encoding="utf-8-sig"))
        if not isinstance(manifest, list):
            raise ValueError(f"{filename}: expected a list")
        for entry in manifest:
            key = (entry["id"], entry["version"])
            if key in seen:
                raise ValueError(f"Duplicate document version: {key}")
            seen.add(key)
            if entry["type"] != expected_type or entry["area"] not in SCOPES:
                raise ValueError(f"Invalid type or area: {key}")
            if entry["access"] not in {"analyst", "public_demo"}:
                raise ValueError(f"Invalid access role: {key}")
            if expected_type == "historical":
                if entry["access"] != "analyst" or entry["valid_from"] is not None or entry["valid_to"] is not None:
                    raise ValueError(f"Historical sources require analyst and unknown validity: {key}")
            else:
                start = date.fromisoformat(entry["valid_from"])
                if entry["valid_to"] and date.fromisoformat(entry["valid_to"]) < start:
                    raise ValueError(f"Invalid validity interval: {key}")
            if entry["area"] == "TEST" and entry["access"] != "analyst":
                raise ValueError(f"Test sources must be analyst-only: {key}")
            p = (root / entry["path"]).resolve()
            docs = (root / "docs").resolve()
            expected_root = (docs / "original") if expected_type == "historical" else docs
            if not p.is_relative_to(expected_root) or (
                expected_type == "synthetic" and p.is_relative_to(docs / "original")
            ):
                raise ValueError(f"Unexpected document path: {key}")
            ext = ".pdf" if expected_type == "historical" else ".md"
            if p.suffix.lower() != ext or not p.is_file():
                raise FileNotFoundError(f"Expected {ext}: {entry['path']}")
            entries.append((entry, p))
    return entries


def extract(entry, path):
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    is_pdf = path.suffix.lower() == ".pdf"
    page_count = empty_pages = None
    if is_pdf:
        from pypdf import PdfReader
        reader = PdfReader(BytesIO(raw))
        page_count = len(reader.pages)
        empty_pages = 0
        units = []
        for number, page in enumerate(reader.pages, 1):
            content = normalize(page.extract_text() or "")
            if not content:
                empty_pages += 1
            units.append((number, None, number, content))
    else:
        text = normalize(raw.decode("utf-8-sig"))
        units = [(None, section, number, content)
                 for number, (section, content) in enumerate(markdown_units(text), 1)]
    chunks = []
    for page, section, unit_number, content in units:
        for start, end, chunk in split_text(content):
            chunks.append(Fragment(len(chunks) + 1, page, section, unit_number, start, end, chunk))
    if not chunks:
        raise ValueError(f"{entry['id']} {entry['version']}: no extractable text; OCR may be needed")
    return digest, page_count, empty_pages, chunks


def prepare(root, profile="full"):
    prepared = []
    for entry, path in load_manifest(root, profile):
        digest, pages, empty, chunks = extract(entry, path)
        print(f"{entry['id']:16} v{entry['version']:5} "
              f"{entry['type']:10} pages={pages or '-'} empty={empty if empty is not None else '-'} "
              f"chunks={len(chunks)}", flush=True)
        if empty:
            print(f"WARNING: {empty} physical page(s) without text in {entry['path']}", flush=True)
        prepared.append((entry, digest, pages, empty, chunks))
    return prepared


def connect():
    import psycopg
    return psycopg.connect(host=os.environ["DB_HOST"], dbname=os.environ["DB_NAME"],
                           user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
                           connect_timeout=5)


def persist(prepared):
    # A single transaction: if any source conflicts, no partial import is committed.
    inserted = skipped = 0
    with connect() as conn:
        with conn.cursor() as cur:
            # Serialise local imports, preventing two runs from interleaving.
            cur.execute("SELECT pg_advisory_xact_lock(202702)")
            for entry, digest, pages, empty, chunks in prepared:
                doc_id, version = entry["id"], entry["version"]
                area_fk = entry["area"] if entry["area"] not in {"ALL", "TEST"} else None
                cur.execute("""
                    INSERT INTO document(id,title,area_code,source_type,scope_code)
                    VALUES (%s,%s,%s,%s,%s) ON CONFLICT (id) DO NOTHING
                """, (doc_id, entry["title"], area_fk, entry["type"], entry["area"]))
                cur.execute("SELECT title,area_code,source_type,scope_code FROM document WHERE id=%s", (doc_id,))
                if cur.fetchone() != (entry["title"], area_fk, entry["type"], entry["area"]):
                    raise ValueError(f"Document identity conflict: {doc_id}")
                cur.execute("""
                    SELECT id, sha256, source_uri, access_role, valid_from::text,
                           valid_to::text, chunker_version, page_count, empty_pages
                    FROM document_version WHERE document_id=%s AND version=%s
                """, (doc_id, version))
                existing = cur.fetchone()
                expected = (digest, entry["path"], entry["access"], entry["valid_from"],
                            entry["valid_to"], CHUNKER_VERSION, pages, empty)
                if existing:
                    if existing[1:] != expected:
                        raise ValueError(f"Immutable version or metadata conflict: {doc_id} v{version}")
                    cur.execute("SELECT count(*) FROM document_chunk WHERE document_version_id=%s",
                                (existing[0],))
                    if cur.fetchone()[0] != len(chunks):
                        raise ValueError(f"Incomplete or inconsistent chunks: {doc_id} v{version}")
                    skipped += 1
                    continue
                cur.execute("""
                    INSERT INTO document_version(document_id,version,sha256,source_uri,access_role,
                        valid_from,valid_to,chunker_version,page_count,empty_pages,ingested_at)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,now()) RETURNING id
                """, (doc_id, version, *expected))
                version_id = cur.fetchone()[0]
                cur.executemany("""
                    INSERT INTO document_chunk(document_version_id,ordinal,page,section,unit_number,
                        char_start,char_end,content) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                """, [(version_id,c.ordinal,c.page,c.section,c.unit_number,c.char_start,c.char_end,c.content)
                      for c in chunks])
                inserted += 1
    print(json.dumps({"inserted_versions": inserted, "unchanged_versions": skipped}, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("/app"))
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--dry-run", action="store_true", help="Extract without connecting to the DB")
    group.add_argument("--ingest", action="store_true", help="Extract and persist")
    parser.add_argument("--profile", choices=["full", "synthetic"], default="full",
                        help="full requires the local PDF corpus; synthetic only reads manifest.json")
    args = parser.parse_args()
    prepared = prepare(args.root, args.profile)
    print(json.dumps({"versions": len(prepared), "chunks": sum(len(x[4]) for x in prepared),
                      "pdf_pages": sum(x[2] or 0 for x in prepared),
                      "empty_pdf_pages": sum(x[3] or 0 for x in prepared)}, ensure_ascii=False))
    if args.ingest:
        persist(prepared)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"INGESTION FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
