"""Read only Word body text, in memory. Never extract files or resolve relationships."""
from io import BytesIO
from xml.parsers import expat
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED, BadZipFile
import struct
import zlib

MAX_BYTES = 2 * 1024 * 1024
MAX_XML = 1024 * 1024
WORD = "http://schemas.openxmlformats.org/wordprocessingml/2006/main "


def body_text(xml):
    parser = expat.ParserCreate(namespace_separator=" ")
    parts = []
    stack = []

    def reject(*args):
        raise ValueError("Unsupported XML")

    def start(tag, attrs):
        if len(stack) >= 64 or (not stack and tag != WORD + "document"):
            reject()
        stack.append(tag)
        if tag in (WORD + "br", WORD + "tab"):
            parts.append(" ")

    def end(tag):
        stack.pop()
        if tag == WORD + "p":
            parts.append("\n")

    def characters(value):
        if len(stack) >= 3 and stack[1] == WORD + "body" and stack[-1] == WORD + "t":
            parts.append(value)

    parser.StartDoctypeDeclHandler = reject
    parser.ExternalEntityRefHandler = reject
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = characters
    parser.Parse(xml, True)
    result = "".join(parts).strip()
    if not result or len(result) > 100_000:
        reject()
    return result


def extract_docx(content):
    if len(content) > MAX_BYTES or not content.startswith(b"PK\x03\x04"):
        raise ValueError("Invalid document")
    try:
        with ZipFile(BytesIO(content)) as archive:
            entries = archive.infolist()
            names = {entry.filename for entry in entries}
            if (len(entries) > 256 or len(names) != len(entries)
                    or not {"[Content_Types].xml", "word/document.xml"} <= names
                    or any(name.lower().endswith("vbaproject.bin") for name in names)):
                raise ValueError("Unsupported package")
            doc = archive.getinfo("word/document.xml")
            if (doc.file_size > MAX_XML or doc.flag_bits & 1
                    or doc.compress_type not in (ZIP_STORED, ZIP_DEFLATED)):
                raise ValueError("Unsupported document")
            with archive.open(doc) as stream:
                xml = stream.read(MAX_XML + 1)
                if len(xml) != doc.file_size or len(xml) > MAX_XML:
                    raise ValueError("Invalid size")
        return body_text(xml)
    except (BadZipFile, expat.ExpatError, zlib.error, EOFError, RuntimeError,
            LookupError, struct.error, OverflowError, OSError) as exc:
        raise ValueError("Unreadable document") from exc
