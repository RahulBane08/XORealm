"""Mutants for gno/r/xorealm/apps/tictactoe: (name, file, old, new, occurrence or None).

Each guard is stated as an English sentence in its name; the mutant makes
the code disagree with that sentence."""

PKG = "gno/r/xorealm/apps/tictactoe"

MUTANTS = [
    ("only the player moves", "tictactoe.gno", "if g.player != cur.Previous().Address() {", "if false {", None),
    ("no moves after the end", "tictactoe.gno", "\tif g.state != Playing {\n\t\tpanic", "\tif false {\n\t\tpanic", None),
    ("cells are 0..8", "tictactoe.gno", "if cell < 0 || cell > 8 {", "if cell < 0 || cell > 9 {", None),
    ("no negative cells", "tictactoe.gno", "if cell < 0 || cell > 8 {", "if cell > 8 {", None),
    ("a taken cell is refused", "tictactoe.gno", "if g.board[cell] != Empty {", "if false {", None),
    ("the AI plays only empty cells", "tictactoe.gno", "if b[i] == Empty && (best < 0 || scores[i] > scores[best]) {", "if best < 0 || scores[i] > scores[best] {", None),
    ("ties go to the lowest cell", "tictactoe.gno", "scores[i] > scores[best]) {", "scores[i] >= scores[best]) {", None),
    ("empty lines win nothing", "tictactoe.gno", "if b[l[0]] != Empty && b[l[0]] == b[l[1]]", "if b[l[0]] == b[l[1]]", None),
    ("a line needs all three", "tictactoe.gno", "b[l[0]] == b[l[1]] && b[l[1]] == b[l[2]]", "b[l[0]] == b[l[1]]", None),
    ("a full board is a draw", "tictactoe.gno", "\t\tif c == Empty {\n\t\t\treturn false", "\t\tif c == Empty && false {\n\t\t\treturn false", None),
    ("a win beats a full board", "tictactoe.gno", "\tswitch winnerOf(b) {", "\tif full(b) {\n\t\treturn Draw\n\t}\n\tswitch winnerOf(b) {", None),
    ("O bits start at 9", "tictactoe.gno", "x |= 1 << uint(9+i)", "x |= 1 << uint(8+i)", None),
    ("the AI waits when the game is over", "tictactoe.gno", "\tif g.state == Playing {\n\t\tin := Input", "\tif true {\n\t\tin := Input", None),
    ("the AI move is a counted hub Use", "tictactoe.gno", "s, _ := hub.Use(cross(cur), id, in, 0)", "s, _ := hub.EvalHexScores(id, in)", None),
    ("replay compares scores", "tictactoe.gno", " && hub.JoinInts(scores) == hub.JoinInts(m.scores)", "", None),
    ("replay compares the cell", "tictactoe.gno", " && cell == m.cell", "", None),
    ("replay compares the input", "tictactoe.gno", "if Input(before) == m.input && ", "if ", None),
    ('a paid model falls back to the free read', 'tictactoe.gno', '\tif hub.Fee(id) == 0 {', '\tif true {', None),
    ("calls that take no ugnot refuse a send", "tictactoe.gno", "if cur.Previous().IsUserCall() && len(unsafe.OriginSend()) > 0 {", "if cur.Previous().IsUserCall() && len(unsafe.OriginSend()) > 99 {", None),
]
