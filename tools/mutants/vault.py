"""Mutants for gno/r/xorealm/vault: (name, file, old, new, occurrence or None).

Each guard is stated as an English sentence in its name; the mutant makes
the code disagree with that sentence."""

PKG = "gno/r/xorealm/vault"

MUTANTS = [
    ("only the agent may propose", "vault.gno", "if caller != v.agent {", "if caller == \"\" {", None),
    ("only the owner may act as owner", "vault.gno", "if v.owner != caller {", "if false && v.owner != caller {", None),
    ("an expired lease stops proposals", "vault.gno", "if t >= v.leaseUntil {", "if false && t >= v.leaseUntil {", None),
    ("a frozen vault pays nothing", "vault.gno", "\tif v.frozen {\n\t\tpanic(\"vault: frozen\")", "\tif false && v.frozen {\n\t\tpanic(\"vault: frozen\")", None),
    ("zero amounts are refused", "vault.gno", "if amount <= 0 {\n\t\tpanic(\"vault: amount must be positive\")", "if amount < 0 {\n\t\tpanic(\"vault: amount must be positive\")", None),
    ("per-payment cap", "vault.gno", "if amount > v.perTx {", "if amount > v.perTx+1 {", None),
    ("24h cap", "vault.gno", "if sum+amount > v.perDay {", "if false && sum+amount > v.perDay {", None),
    ("lifetime cap", "vault.gno", "if v.lifetimePaid+amount > v.lifetime {", "if v.lifetimePaid > v.lifetime {", None),
    ("balance check", "vault.gno", "if amount > v.balance {\n\t\tpanic(\"vault: insufficient balance\")", "if false && amount > v.balance {\n\t\tpanic(\"vault: insufficient balance\")", None),
    ("unconfirmed 24h cap", "vault.gno", "&& newSum+amount > v.newPerDay {", "&& newSum > v.newPerDay {", None),
    ("ALLOW pays the exact amount", "vault.gno", "\tsend(cur, to, amount)\n", "\tsend(cur, to, amount-1)\n", None),
    ("ALLOW debits the balance", "vault.gno", "\tv.balance -= amount\n\tv.lifetimePaid += amount", "\tv.lifetimePaid += amount", None),
    ("one held payment at a time", "vault.gno", "if t-v.pending.created < ReviewTTL {", "if false && t-v.pending.created < ReviewTTL {", None),
    ("an expired hold cannot be approved", "vault.gno", "if t-p.created >= ReviewTTL {", "if false && t-p.created >= ReviewTTL {", None),
    ("Approve rechecks limits", "vault.gno", "\tv.checkLimits(p.to, p.amount, t)\n\tv.pending = nil", "\tv.pending = nil", None),
    ("the latch blocks re-entry", "vault.gno", "func notBusy() {\n\tif busy {", "func notBusy() {\n\tif false && busy {", None),
    ("deposits come from a direct user call", "vault.gno", "if !cur.Previous().IsUserCall() {\n\t\tpanic(\"vault: deposit", "if false && !cur.Previous().IsUserCall() {\n\t\tpanic(\"vault: deposit", None),
    ("deposits are ugnot only", "vault.gno", 'sent[0].Denom != "ugnot" ||', "", None),
    ("withdraw cannot exceed the balance", "vault.gno", "if amount <= 0 || amount > v.balance {", "if amount <= 0 {", None),
    ("risk first on ties", "vault.gno", "\tif scores[2] == top {\n\t\treturn Block", "\tif scores[2] > top {\n\t\treturn Block", None),
    ("ALLOW needs the margin", "vault.gno", "if scores[0]-other < AllowMargin {", "if scores[0]-other < 1 {", None),
    ("cancel clears the hold", "vault.gno", "\tv.pending = nil\n\tv.receipts[(p.receiptNo-1)%MaxReceipts].outcome = \"cancelled", "\tv.receipts[(p.receiptNo-1)%MaxReceipts].outcome = \"cancelled", None),
    ("BLOCK wins a tie with REVIEW", "vault.gno", "\tif scores[2] == top {\n\t\treturn Block\n\t}\n\tif scores[1] == top {", "\tif scores[1] == top {\n\t\treturn Review\n\t}\n\tif scores[2] == top {", None),
    ("lookalikes never ALLOW", "vault.gno", "if (feat[NearBit/8]>>uint(NearBit%8))&1 == 1 {", "if false && (feat[NearBit/8]>>uint(NearBit%8))&1 == 1 {", None),
    ("24h window counts 25 hour buckets", "vault.gno", "if b.count > 0 && nh-b.hour <= 24 {", "if b.count > 0 && nh-b.hour < 24 {", None),
    ("revoking the agent cancels a held payment", "vault.gno", "\tv.agent = \"\"\n\tv.dropHeld(", "\tv.agent = \"\"\n\t_ = (", None),
    ("replacing the agent cancels a held payment", "vault.gno", "\tv.dropHeld(\"cancelled: the agent was replaced\")", "\t_ = \"cancelled: the agent was replaced\"", None),
    ("only the owner deposits", "vault.gno", "\tv := ownerOf(id, cur.Previous().Address())\n\tif v.balance+sent[0].Amount > MaxAmount {", "\tv := get(id)\n\tif v.balance+sent[0].Amount > MaxAmount {", None),
    ("one spelling per address", "vault.gno", "func canon(a address) address { return address(strings.ToLower(a.String())) }", "func canon(a address) address { return address(strings.TrimSpace(a.String())) }", None),
    ("the 32-payments cap", "vault.gno", "if count+1 > MaxPaymentsPer24h {", "if count > MaxPaymentsPer24h {", None),
    ("an expired hold is not shown as held", "vault.gno", "return v.pending != nil && t-v.pending.created < ReviewTTL", "return v.pending != nil", None),
]
