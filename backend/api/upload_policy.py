from pathlib import Path


def check_upload(kind, upload):
    """Check new uploads independently of the browser's MIME hint."""
    if upload.size > 50 * 1024 * 1024:
        raise ValueError("Uploads must be 50 MiB or smaller.")
    extension = Path(upload.name).suffix.lower()
    upload.seek(0)
    header = upload.read(32)
    upload.seek(0)
    if kind == "image" and extension in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
        from PIL import Image
        try:
            with Image.open(upload) as image:
                if image.format != Image.registered_extensions()[extension] or image.width * image.height > 40000000:
                    raise ValueError("Invalid image or dimensions.")
                image.verify()
        except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
            raise ValueError("Choose a valid image.") from exc
        finally:
            upload.seek(0)
        return
    if kind == "video":
        if extension in {".mp4", ".mov", ".m4v"} and header[4:8] == b"ftyp":
            return
        if extension == ".webm" and header.startswith(b"\x1a\x45\xdf\xa3"):
            return
    if kind == "document":
        signatures = {".pdf": b"%PDF-", ".doc": b"\xd0\xcf\x11\xe0",
                      ".docx": b"PK\x03\x04", ".odt": b"PK\x03\x04", ".rtf": b"{\\rtf"}
        if extension in signatures and header.startswith(signatures[extension]):
            return
        if extension == ".txt" and header and b"\x00" not in header:
            return
    raise ValueError("Choose a supported file matching the selected media type.")
