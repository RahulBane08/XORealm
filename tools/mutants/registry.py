"""Mutants for gno/r/citadel/registry: (name, file, old, new, occurrence or None)."""

PKG = "gno/r/citadel/registry"

MUTANTS = [
    ("no uploader check", "registry.gno", "if u.uploader != caller {", "if false && u.uploader != caller {", None),
    ("no hash check", "registry.gno", "if gm.Hash(u.buf) != u.sha {", "if false && gm.Hash(u.buf) != u.sha {", None),
    ("no completeness check", "registry.gno", "if len(u.buf) != u.total {", "if false && len(u.buf) != u.total {", None),
    ("no size bound on Append", "registry.gno", "if len(u.buf)+len(chunk) > u.total {", "if false && len(u.buf)+len(chunk) > u.total {", None),
    ("no duplicate check at Begin", "registry.gno", "\tif byHash.Has(sha256hex) {", "\tif false && byHash.Has(sha256hex) {", None),
    ("upload kept after Finish", "registry.gno", "\tuploads.Remove(k)\n", "\n", None),
    ("open-upload cap off by one", "registry.gno", "if count(&open, c) >= MaxOpenUploads {", "if count(&open, c) > MaxOpenUploads {", None),
    ("sha check accepts uppercase", "registry.gno", "c >= 'a' && c <= 'f'", "c >= 'a' && c <= 'f' || c >= 'A' && c <= 'F'", None),
    ("min size 6", "registry.gno", "if totalBytes < 7 ||", "if totalBytes < 6 ||", None),
    ("Verify always true", "registry.gno", "return gm.Hash(v.(string)) == e.sha", "return gm.Hash(v.(string)) == e.sha || true", None),
    ("empty chunk allowed", "registry.gno", "if len(chunk) == 0 {", "if false && len(chunk) == 0 {", None),
    ("model cap ignores open uploads", "registry.gno", "if count(&perOwner, c)+count(&open, c) >= MaxModelsPerUploader {", "if count(&perOwner, c) >= MaxModelsPerUploader {", None),
    ("home page unbounded", "registry.gno", "models.ReverseIterateByOffset(0, renderLimit, func", "models.ReverseIterateByOffset(0, renderLimit+1, func", None),
    ("non-canonical model id accepted", "registry.gno", "strconv.Itoa(id) != req.GetVar(\"id\") || ", "", None),
]
