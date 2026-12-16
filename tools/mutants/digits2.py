"""Mutants for gno/r/xorealm/apps/digits: (name, file, old, new, occurrence or None)."""

PKG = "gno/r/xorealm/apps/digits"

MUTANTS = [
    ("Record is a counted hub Use", "digits.gno", "return hub.Use(cross(cur), id, in, 0)", "return hub.EvalHexScores(id, in)", None),
    ("no input length check", "digits.gno", "if len(inputHex) != inputHexLen {", "if false && len(inputHex) != inputHexLen {", None),
    ("no model pin check", "digits.gno", "if id == 0 {", "if false && id == 0 {", None),
    ("receipt off by one", "digits.gno", "receipts[(total-1)%MaxReceipts] = &receipt{", "receipts[total%MaxReceipts] = &receipt{", None),
    ("evicted receipt still served", "digits.gno", "if n < 1 || n > total || n <= total-MaxReceipts {\n\t\tpanic", "if n < 1 || n > total {\n\t\tpanic", None),
    ("input not lowercased", "digits.gno", "input: strings.ToLower(inputHex)", "input: inputHex", None),
    ("svg nibble order swapped", "digits.gno", "inputHex[2*(i/8)+1-((i%8)/4)]", "inputHex[2*(i/8)+((i%8)/4)]", None),
    ("svg bit order", "digits.gno", "if (nib>>uint(i%4))&1 == 1 {", "if (nib>>uint(3-i%4))&1 == 1 {", None),
    ("svg row/col swapped", "digits.gno", "d.WriteString(\"M\" + strconv.Itoa(i%28) + \" \" + strconv.Itoa(i/28)", "d.WriteString(\"M\" + strconv.Itoa(i/28) + \" \" + strconv.Itoa(i%28)", None),
    ("Record returns count-1", "digits.gno", "\treturn total\n}", "\treturn total - 1\n}", None),
    ("non-canonical receipt id accepted", "digits.gno", "strconv.Itoa(n) != req.GetVar(\"n\") || ", "", None),
    ('a paid model falls back to the free read', 'digits.gno', '\tif hub.Fee(id) == 0 {', '\tif true {', None),
    ("calls that take no ugnot refuse a send", "digits.gno", "if cur.Previous().IsUserCall() && len(unsafe.OriginSend()) > 0 {", "if cur.Previous().IsUserCall() && len(unsafe.OriginSend()) > 99 {", None),
]
