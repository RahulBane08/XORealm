"""Mutants for gno/p/xorealm/guard (moved from the vault, 15 Dec): (name, file, old, new, occurrence or None).

Each guard is stated as an English sentence in its name; the mutant makes
the code disagree with that sentence."""

PKG = "gno/p/xorealm/guard"

MUTANTS = [
    ("zero amounts are refused", "guard.gno", "if amount <= 0 {", "if amount < 0 {", None),
    ("per-payment cap", "guard.gno", "if amount > s.PerTx {", "if amount > s.PerTx+1 {", None),
    ("24h cap", "guard.gno", "if amount > s.PerDay-sum {", "if amount > s.PerDay-sum+1 {", None),
    ("lifetime cap", "guard.gno", "if amount > s.Lifetime-s.LifetimePaid {", "if amount > s.Lifetime-s.LifetimePaid+1 {", None),
    ("lifetime before balance", "guard.gno", "\tif amount > s.Lifetime-s.LifetimePaid {\n\t\treturn \"over the lifetime cap\"\n\t}\n\tif amount > bal {\n\t\treturn \"insufficient balance\"\n\t}", "\tif amount > bal {\n\t\treturn \"insufficient balance\"\n\t}\n\tif amount > s.Lifetime-s.LifetimePaid {\n\t\treturn \"over the lifetime cap\"\n\t}", None),
    ("balance check", "guard.gno", "if amount > bal {", "if amount > bal+1 {", None),
    ("the 32-payments cap", "guard.gno", "if count+1 > MaxPaymentsPer24h {", "if count > MaxPaymentsPer24h {", None),
    ("distinct recipients cap", "guard.gno", "if recipients > s.RecipientsPerDay {", "if recipients > s.RecipientsPerDay+1 {", None),
    ("unconfirmed 24h cap", "guard.gno", "&& amount > s.NewPerDay-newSum {", "&& amount > s.NewPerDay-newSum+1 {", None),
    ("confirmed recipients skip the unconfirmed cap", "guard.gno", "if !contains(s.Confirmed, to) && amount > s.NewPerDay", "if amount > s.NewPerDay", None),
    ("unconfirmed sum counts only unconfirmed", "guard.gno", "\t\t\tif !s.HistConf[i] {", "\t\t\tif !s.HistConf[i] || true {", None),
    ("24h window counts 25 hour buckets", "guard.gno", "if b.Count > 0 && nh-b.Hour >= 0 && nh-b.Hour <= 24 {", "if b.Count > 0 && nh-b.Hour >= 0 && nh-b.Hour < 24 {", None),
    ("window ends after 25 hours", "guard.gno", "if b.Count > 0 && nh-b.Hour >= 0 && nh-b.Hour <= 24 {", "if b.Count > 0 && nh-b.Hour >= 0 && nh-b.Hour <= 25 {", None),
    ("lifetime total recorded", "guard.gno", "\ts.LifetimePaid += amount\n", "\n", None),
    ("history capped at HistCap", "guard.gno", "if len(s.Hist) > HistCap {", "if len(s.Hist) > HistCap+1 {", None),
    ("confirmation flags drop with entries", "guard.gno", "\t\ts.HistConf = s.HistConf[len(s.HistConf)-HistCap:]\n", "\n", None),
    ("flag is confirmed-when-paid", "guard.gno", "s.HistConf = append(s.HistConf, contains(s.Confirmed, to))", "s.HistConf = append(s.HistConf, true)", None),
    ("stale hour slot resets", "guard.gno", "\tif b.Hour != h {", "\tif false && b.Hour != h {", None),
    ("week totals cover 168 hours only", "guard.gno", "nh-b.Hour < 168 {", "nh-b.Hour < 169 {", None),
    ("confirmed list capped", "guard.gno", "if len(s.Confirmed) >= MaxConfirmed {", "if len(s.Confirmed) > MaxConfirmed {", None),
    ("confirm is idempotent", "guard.gno", "\tif contains(s.Confirmed, to) {\n\t\treturn \"\"", "\tif false {\n\t\treturn \"\"", None),
    ("unconfirm removes", "guard.gno", "\t\tif x != to {", "\t\tif true {", None),
    ("risk first on ties", "guard.gno", "\tif scores[2] == top {\n\t\treturn Block", "\tif scores[2] == top && false {\n\t\treturn Block", None),
    ("BLOCK wins a tie with REVIEW", "guard.gno", "\tif scores[2] == top {\n\t\treturn Block\n\t}\n\tif scores[1] == top {\n\t\treturn Review\n\t}", "\tif scores[1] == top {\n\t\treturn Review\n\t}\n\tif scores[2] == top {\n\t\treturn Block\n\t}", None),
    ("ALLOW needs the margin", "guard.gno", "if scores[0]-other < AllowMargin {", "if scores[0]-other < AllowMargin-1 {", None),
    ("margin over BLOCK too", "guard.gno", "\tif scores[2] > other {", "\tif false {", None),
    ("lookalikes never ALLOW", "guard.gno", "if (feat[NearBit/8]>>uint(NearBit%8))&1 == 1 {", "if false {", None),
    ("counterfactual prefers a confirmed recipient", "guard.gno", "if !contains(s.Confirmed, to) && len(s.Confirmed) > 0 {", "if false {", None),
    ("counterfactual halves", "guard.gno", "s.Features(to, amount/2, bal, t)", "s.Features(to, amount, bal, t)", None),
    ("replay compares scores", "guard.gno", "if scores[i] != gotScores[i] {", "if scores[i] != gotScores[i] && false {", None),
    ("replay compares verdict", "guard.gno", "|| gotVerdict != verdict {", "{", None),
    ('window ignores future buckets', 'guard.gno', 'nh-b.Hour >= 0 && nh-b.Hour <= 24 {', 'nh-b.Hour <= 24 {', None),
    ('window ignores future history', 'guard.gno', 'if h.Time <= t && nh-h.Time/3600 <= 24 {', 'if nh-h.Time/3600 <= 24 {', None),
    ('replay copies the expected scores', 'guard.gno', '\tscores = want\n', '\t_ = want\n', None),
]
