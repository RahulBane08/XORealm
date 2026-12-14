"""GM1 reference encoder + evaluator (pure Python ints, no numpy) per INTERFACES-v0.md.

Argmax tie-break: lowest index wins (INTERFACES-v0 does not say; flagged in README).
"""
import struct


def encode_bin_layer(n_in, mode, thr, weight_bits):
    """weight_bits: list of nOut lists of n_in ints (0/1). bit 1 == weight +1."""
    words = (n_in + 63) // 64
    out = struct.pack("<BHHB", 2, n_in, len(thr), mode)
    for j, t in enumerate(thr):
        out += struct.pack("<h", int(t))
        ws = [0] * words
        for i, b in enumerate(weight_bits[j]):
            if b:
                ws[i // 64] |= 1 << (i % 64)
        out += b"".join(struct.pack("<Q", w) for w in ws)
    return out


def encode_model(n_in_bits, layers):
    return b"GM1" + struct.pack("<BHB", 1, n_in_bits, len(layers)) + b"".join(layers)


def parse(model):
    assert model[:3] == b"GM1", "bad magic"
    ver, n_in_bits, n_layers = struct.unpack_from("<BHB", model, 3)
    assert ver == 1
    p = 7
    layers = []
    for _ in range(n_layers):
        typ = model[p]
        if typ == 2:
            _, n_in, n_out, mode = struct.unpack_from("<BHHB", model, p)
            p += 6
            words = (n_in + 63) // 64
            neurons = []
            for _ in range(n_out):
                (thr,) = struct.unpack_from("<h", model, p)
                p += 2
                ws = list(struct.unpack_from("<%dQ" % words, model, p))
                p += 8 * words
                neurons.append((thr, ws))
            layers.append(("BIN", n_in, mode, neurons))
        elif typ == 1:
            _, n_in, n_gates = struct.unpack_from("<BHH", model, p)
            p += 5
            gates = [struct.unpack_from("<HH", model, p + 4 * g) for g in range(n_gates)]
            p += 4 * n_gates
            (n_out,) = struct.unpack_from("<H", model, p)
            p += 2
            outs = list(struct.unpack_from("<%dH" % n_out, model, p))
            p += 2 * n_out
            layers.append(("NAND", n_in, gates, outs))
        else:
            raise ValueError("unknown layer type %d" % typ)
    assert p == len(model), "trailing bytes"
    return n_in_bits, layers


def bytes_to_bits(data, n):
    return [(data[i // 8] >> (i % 8)) & 1 for i in range(n)]


def bits_to_bytes(bits):
    out = bytearray((len(bits) + 7) // 8)
    for i, b in enumerate(bits):
        if b:
            out[i // 8] |= 1 << (i % 8)
    return bytes(out)


def evaluate(model, input_bytes):
    """returns dict: {'bits': [...]} or {'scores': [...], 'argmax': k}"""
    n_in_bits, layers = parse(model)
    x = bytes_to_bits(input_bytes, n_in_bits)
    for li, layer in enumerate(layers):
        if layer[0] == "BIN":
            _, n_in, mode, neurons = layer
            assert len(x) == n_in
            words = (n_in + 63) // 64
            xw = [0] * words
            for i, b in enumerate(x):
                if b:
                    xw[i // 64] |= 1 << (i % 64)
            mask_last = (1 << (n_in - 64 * (words - 1))) - 1
            agrees = []
            for thr, ws in neurons:
                pc = 0
                for w in range(words):
                    v = ws[w] ^ xw[w]
                    if w == words - 1:
                        v &= mask_last
                    pc += bin(v).count("1")
                agrees.append((n_in - pc, thr))
            if mode == 0:
                x = [int(a >= t) for a, t in agrees]
            else:
                assert li == len(layers) - 1, "mode 1 must be last"
                scores = [a - t for a, t in agrees]
                best = 0
                for j in range(1, len(scores)):
                    if scores[j] > scores[best]:
                        best = j
                return {"scores": scores, "argmax": best}
        else:
            _, n_in, gates, outs = layer
            w = list(x)
            for a, b in gates:
                w.append(1 - (w[a] & w[b]))
            x = [w[o] for o in outs]
    return {"bits": x}
