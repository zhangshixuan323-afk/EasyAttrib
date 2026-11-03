"""Assemble the local user distribution from wheels and curated starter files."""
import hashlib
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.1.0"


def build():
    entries = {}
    for path in (ROOT / "delivery").rglob("*"):
        if path.is_file() and path.suffix in {".md", ".py", ".json"}:
            entries[path.relative_to(ROOT / "delivery").as_posix()] = path.read_bytes()
    for name in (f"easyattrib-{VERSION}-py3-none-any.whl", f"easyattrib_echo-{VERSION}-py3-none-any.whl"):
        entries["wheels/" + name] = (ROOT / "dist" / name).read_bytes()
    for name in ("datasets.md", "methods.md", "reproduce.md", "add-method.md", "add-dataset.md"):
        entries["guides/" + name] = (ROOT / "docs" / name).read_bytes()
    entries["THIRD_PARTY_NOTICES.md"] = (ROOT / "THIRD_PARTY_NOTICES.md").read_bytes()
    for path in (ROOT / "licenses").glob("*.txt"):
        entries["licenses/" + path.name] = path.read_bytes()
    entries["ECHO-NOTICE.md"] = (ROOT / "plugins/echo/NOTICE.md").read_bytes()
    entries["SHA256SUMS"] = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n"
                                     for name, data in sorted(entries.items())).encode()
    output = ROOT / "dist" / f"easyattrib-m1-{VERSION}.zip"
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(entries.items()):
            info = zipfile.ZipInfo(name, date_time=(2026, 11, 3, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, data)
    print(f"Created {output} ({output.stat().st_size} bytes; {len(entries)} files)")
    return output


if __name__ == "__main__":
    build()
