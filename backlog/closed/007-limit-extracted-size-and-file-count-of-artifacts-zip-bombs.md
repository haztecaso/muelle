+++
title = "Limit extracted size and file count of artifacts (zip bombs)"
type = "idea"
origin = "manual"
created = 2026-11-04
labels = [
    "enhancement",
]
github = 17
prs = [
    22,
]
closed = "implemented"
closed_at = 2026-11-04
+++

`maxArtifactBytes` bounds the download only. Extraction (`src/muelle/archive.py`) has no limit on the uncompressed size or the number of members, so a small artifact can expand into tens of GB (zip bomb) or millions of files and fill `baseDir`, which usually shares a filesystem with the rest of the host.

Requires a valid request (site secret today), but anything that can deploy a preview can trigger it.

## Proposal

- `maxExtractedBytes` (default e.g. 4× `maxArtifactBytes`, or 1 GiB) and `maxArtifactFiles` (e.g. 50 000) options, passed through `MUELLE_CONFIG`.
- Before `extractall`, sum the declared sizes (`ZipInfo.file_size`, `TarInfo.size`) and count members; reject with `ArchiveError` over either limit.
- Declared sizes can lie for zip (`zipfile` stops at the declared size with a CRC error, so the sum is a real bound for zip; tar sizes are exact). A streamed copy with a running byte count would close any remaining gap if needed.
- Unit tests with a small, highly compressible archive above the limit.
