"""GM1 reference: encoder, validating parser and evaluator in plain Python ints.

This is the Python side of every "Gno == Python" check. It follows the same
rules as gno/p/citadel/gm (see gm.gno): the same structural checks with the
same messages, the same integer arithmetic, and the same tie rule (the first
index holding the highest score wins).

Byte format (little-endian, bits LSB-first):
    header: "GM1" | u8 version (1) | u16 nInBits | u8 nLayers
    layer:  u8 type (2) | u16 nIn | u16 nOut | u8 mode
            per neuron: i16 thr | ceil(nIn/64) u64 weight words
"""
import hashlib
import struct

MAX_BYTES = 262144
MAX_WIDTH = 4096
MAX_LAYERS = 16


class GM1Error(ValueError):
    """Raised with the same message the Gno package panics with."""


def encode(n_in_bits, layers):
    """layers: list of (nIn, mode, [(thr, weight_int), ...]); returns bytes."""
    b = bytearray(b"GM1" + struct.pack("<BHB", 1, n_in_bits, len(layers)))
    for n_in, mode, neurons in layers:
        b += struct.pack("<BHHB", 2, n_in, len(neurons), mode)
        words = (n_in + 63) // 64
        for thr, w in neurons:
            b += struct.pack("<h", thr) + w.to_bytes(8 * words, "little")
    return bytes(b)


def parse(b):
    """Validate GM1 bytes and return (nInBits, layers) as encode() takes them."""
    if len(b) > MAX_BYTES:
        raise GM1Error("gm: model too large")
    if len(b) < 7 or b[:3] != b"GM1" or b[3] != 1:
        raise GM1Error("gm: bad header")
    n_in_bits = b[4] | b[5] << 8
    if n_in_bits == 0 or n_in_bits > MAX_WIDTH:
        raise GM1Error("gm: bad input width")
    nl = b[6]
    if nl == 0 or nl > MAX_LAYERS:
        raise GM1Error("gm: bad layer count")
    prev, p, layers = n_in_bits, 7, []
    for li in range(nl):
        if p + 6 > len(b):
            raise GM1Error("gm: truncated layer header")
        if b[p] != 2:
            raise GM1Error("gm: unsupported layer type")
        _, n_in, n_out, mode = struct.unpack_from("<BHHB", b, p)
        if n_in == 0 or n_out == 0 or n_in > MAX_WIDTH or n_out > MAX_WIDTH:
            raise GM1Error("gm: bad layer size")
        if n_in != prev:
            raise GM1Error("gm: layer width mismatch")
        if mode > 1:
            raise GM1Error("gm: bad mode")
        if mode == 1 and li != nl - 1:
            raise GM1Error("gm: mode 1 must be last")
        if mode == 0 and li == nl - 1:
            raise GM1Error("gm: last layer must be mode 1")
        words = (n_in + 63) // 64
        p += 6
        if n_out * (2 + 8 * words) > len(b) - p:
            raise GM1Error("gm: truncated layer")
        neurons = []
        for _ in range(n_out):
            (thr,) = struct.unpack_from("<h", b, p)
            w = int.from_bytes(b[p + 2:p + 2 + 8 * words], "little")
            neurons.append((thr, w))
            p += 2 + 8 * words
        layers.append((n_in, mode, neurons))
        prev = n_out
    if p != len(b):
        raise GM1Error("gm: trailing bytes")
    return n_in_bits, layers


def evaluate(b, inp):
    """Run model bytes b on input bytes inp; returns (scores, class)."""
    n_in_bits, layers = parse(b)
    if len(inp) != (n_in_bits + 7) // 8:
        raise GM1Error("gm: bad input length")
    x = int.from_bytes(inp, "little") & ((1 << n_in_bits) - 1)
    for n_in, mode, neurons in layers:
        mask = (1 << n_in) - 1
        agree = [n_in - ((w ^ x) & mask).bit_count() for _, w in neurons]
        if mode == 0:
            x = sum(1 << j for j, (a, (t, _)) in enumerate(zip(agree, neurons)) if a >= t)
            continue
        scores = [a - t for a, (t, _) in zip(agree, neurons)]
        best = 0
        for j in range(1, len(scores)):
            if scores[j] > scores[best]:
                best = j
        return scores, best
    raise GM1Error("gm: last layer must be mode 1")


def pack_bits(bits):
    """Pack a list of 0/1 into bytes, bit i -> byte i//8, bit i%8 (LSB-first)."""
    out = bytearray((len(bits) + 7) // 8)
    for i, v in enumerate(bits):
        if v:
            out[i // 8] |= 1 << (i % 8)
    return bytes(out)


def sha256_hex(b):
    return hashlib.sha256(b).hexdigest()
