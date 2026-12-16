"""Mutants for gno/r/xorealm/apps/vault: (name, file, old, new, occurrence or None).

Each guard is stated as an English sentence in its name; the mutant makes
the code disagree with that sentence."""

PKG = "gno/r/xorealm/apps/vault"

MUTANTS = [
    ("the decision is a counted hub Use", "vault.gno", "s, _ := hub.Use(cross(cur), id, toHex(feat), 0)", "s, _ := hub.EvalBytes(id, feat)", None),
    ("frozen first", "vault.gno", "\tif v.frozen {\n\t\tpanic(\"vault: frozen\")", "\tif false && v.frozen {\n\t\tpanic(\"vault: frozen\")", None),
    ("guard reason enforced", "vault.gno", "if r := v.Check(to.String(), amount, v.balance, t); r != \"\" {", "if r := v.Check(to.String(), amount, v.balance, t); false && r != \"\" {", None),
    ("only the agent may propose", "vault.gno", "if caller != v.agent {", "if caller == \"\" {", None),
    ("only the owner may act as owner", "vault.gno", "if v.owner != caller {", "if false && v.owner != caller {", None),
    ("an expired lease stops proposals", "vault.gno", "if t >= v.leaseUntil {", "if false && t >= v.leaseUntil {", None),
    ("a frozen vault pays nothing", "vault.gno", "\tif v.frozen {\n\t\tpanic(\"vault: frozen\")", "\tif false && v.frozen {\n\t\tpanic(\"vault: frozen\")", None),
    ("ALLOW pays the exact amount", "vault.gno", "\tsend(cur, to, amount)\n", "\tsend(cur, to, amount-1)\n", None),
    ("ALLOW debits the balance", "vault.gno", "\tv.balance -= amount\n\tv.Record(", "\tv.Record(", None),
    ("one held payment at a time", "vault.gno", "if t-v.pending.created < ReviewTTL {", "if false && t-v.pending.created < ReviewTTL {", None),
    ("an expired hold cannot be approved", "vault.gno", "if t-p.created >= ReviewTTL {", "if false && t-p.created >= ReviewTTL {", None),
    ("Approve rechecks limits", "vault.gno", "\tv.checkLimits(p.to, p.amount, t)\n\tv.pending = nil", "\tv.pending = nil", None),
    ("the latch blocks re-entry", "vault.gno", "func notBusy() {\n\tif busy {", "func notBusy() {\n\tif false && busy {", None),
    ("deposits come from a direct user call", "vault.gno", "if !cur.Previous().IsUserCall() {\n\t\tpanic(\"vault: deposit", "if false && !cur.Previous().IsUserCall() {\n\t\tpanic(\"vault: deposit", None),
    ("deposits are ugnot only", "vault.gno", 'sent[0].Denom != "ugnot" ||', "", None),
    ("withdraw cannot exceed the balance", "vault.gno", "if amount <= 0 || amount > v.balance {", "if amount <= 0 {", None),
    ("cancel clears the hold", "vault.gno", "\tv.pending = nil\n\tv.receipts[(p.receiptNo-1)%MaxReceipts].outcome = \"cancelled", "\tv.receipts[(p.receiptNo-1)%MaxReceipts].outcome = \"cancelled", None),
    ("revoking the agent cancels a held payment", "vault.gno", "\tv.agent = \"\"\n\tv.dropHeld(", "\tv.agent = \"\"\n\t_ = (", None),
    ("replacing the agent cancels a held payment", "vault.gno", "\tv.dropHeld(\"cancelled: the agent was replaced\")", "\t_ = \"cancelled: the agent was replaced\"", None),
    ("only the owner deposits", "vault.gno", "\tv := ownerOf(id, cur.Previous().Address())\n\tif sent[0].Amount > MaxAmount-v.balance {", "\tv := get(id)\n\tif sent[0].Amount > MaxAmount-v.balance {", None),
    # 16 Dec mainnet money review
    ("the deposit cap cannot overflow", "vault.gno", "if sent[0].Amount > MaxAmount-v.balance {", "if v.balance+sent[0].Amount > MaxAmount {", None),
    ("the deposit cap allows exactly the limit", "vault.gno", "if sent[0].Amount > MaxAmount-v.balance {", "if sent[0].Amount >= MaxAmount-v.balance {", None),
    ("approve names the reviewed receipt", "vault.gno", "\tif p.receiptNo != receiptNo {\n\t\tpanic(\"vault: a different payment is held\")\n\t}\n\tt := now()", "\tt := now()", None),
    ("cancel names the reviewed receipt", "vault.gno", "\tif p.receiptNo != receiptNo {\n\t\tpanic(\"vault: a different payment is held\")\n\t}\n\tv.pending = nil\n\tv.receipts[(p.receiptNo-1)%MaxReceipts].outcome = \"cancelled", "\tv.pending = nil\n\tv.receipts[(p.receiptNo-1)%MaxReceipts].outcome = \"cancelled", None),
    ("calls that take no ugnot refuse a send", "vault.gno", "if cur.Previous().IsUserCall() && len(unsafe.OriginSend()) > 0 {", "if false {", None),
    ("one spelling per address", "vault.gno", "return address(strings.ToLower(a.String()))", "return address(strings.TrimSpace(a.String()))", None),
    ("an expired hold is not shown as held", "vault.gno", "return v.pending != nil && t-v.pending.created < ReviewTTL", "return v.pending != nil", None),
    ('a paid model falls back to the free read', 'vault.gno', '\tif hub.Fee(id) == 0 {', '\tif true {', None),
]
