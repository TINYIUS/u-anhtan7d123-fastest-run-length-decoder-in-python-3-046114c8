"""Fast run-length decoder.

The input is one line of pairs such as ``a3b2c1`` and the answer is the
decoded string ``aaabbc``.  Small inputs use a plain byte loop.  Large
inputs use the bytes of the input as lanes of a big integer (SWAR):
each input byte sits in the low half of a 16-bit lane, so shifts,
masks and small multiplications act on every lane at once in C.
That turns each pair into one or two 16-bit codes -- one code for the
last two digits of the count, plus one code for each higher digit --
and a prebuilt table of byte strings expands the codes with a single
join.  A code's high byte names the letter and the digit place, its
low byte holds the digit (or the last two digits) plus one, so no
code byte is zero and deleting zero bytes compacts the codes.
"""

import os


def decode_small(data):
    parts = []
    append = parts.append
    letter = b""
    count = 0
    for byte in data:
        if 48 <= byte <= 57:
            count = count * 10 + byte - 48
        elif byte != 10:
            if count:
                append(letter * count)
                count = 0
            letter = bytes([byte])
    append(letter * count)
    return b"".join(parts)


def build_parts(maxlen):
    # Table indexed by code: high byte is the letter (plus an offset
    # per digit place), low byte is the digit value plus one.  The
    # last-two-digits chunk uses the letter itself as the high byte.
    parts = [b""] * (253 << 8)
    for letter in range(26):
        ch = bytes([97 + letter])
        base = (97 + letter) << 8
        parts[base + 1:base + 101] = [ch * low for low in range(100)]
        if maxlen >= 3:
            base = (123 + letter) << 8
            parts[base + 1:base + 11] = [
                ch * (digit * 100) for digit in range(10)
            ]
        if maxlen >= 4:
            base = (149 + letter) << 8
            parts[base + 1:base + 11] = [
                ch * (digit * 1000) for digit in range(10)
            ]
    return parts


def decode_large(data):
    n = len(data)
    digit_table = bytes(1 if 48 <= i <= 57 else 0 for i in range(256))

    # Expand the input to 16-bit lanes: lane i holds input byte i.
    lanes = bytearray(2 * n)
    lanes[0::2] = data.translate(digit_table)
    d1 = int.from_bytes(lanes, "little")  # 1 in each digit lane
    lanes = bytearray(2 * n)
    lanes[0::2] = data
    x = int.from_bytes(lanes, "little")
    dmask = d1 * 65535  # 0xFFFF in each digit lane
    a = x & ~dmask  # the letter in each letter lane, else 0

    # c1 marks digit lanes with at least one more digit after them,
    # c2 those with at least two more, and so on.  Together they give
    # the longest count and the place of every digit.
    s1 = d1 >> 16
    c1 = d1 & s1
    c2 = c3 = c4 = c5 = c6 = 0
    s2 = s3 = s4 = s5 = s6 = 0
    if c1:
        s2 = d1 >> 32
        c2 = c1 & s2
        if c2:
            s3 = d1 >> 48
            c3 = c2 & s3
            if c3:
                s4 = d1 >> 64
                c4 = c3 & s4
                if c4:
                    s5 = d1 >> 80
                    c5 = c4 & s5
                    if c5:
                        s6 = d1 >> 96
                        c6 = c5 & s6
    if c6:
        maxlen = 7
    elif c5:
        maxlen = 6
    elif c4:
        maxlen = 5
    elif c3:
        maxlen = 4
    elif c2:
        maxlen = 3
    elif c1:
        maxlen = 2
    else:
        maxlen = 1

    # Propagate each pair's letter forward across its digit lanes.
    for _ in range(maxlen):
        a |= (a << 16) & dmask

    ones1 = d1 & ~s1  # lanes holding the last digit of a count
    ones_mask = ones1 * 65535
    dv = x & (d1 * 15)  # digit values (low nibble), else 0

    # Last two digits of each count, plus one, in the ones lane:
    # the ones digit plus ten times the tens digit shifted forward.
    lowcount = ((dv + (dv << 16) * 10) & ones_mask) + ones1

    # Assemble codes.  The letter shifted into the high byte plus an
    # offset per place; the low byte is the digit value plus one.
    code = (a << 8) + lowcount
    mask = ones_mask
    if maxlen >= 3:
        hundreds1 = c2 & ~s3
        hundreds_mask = hundreds1 * 65535
        code += 6656 * hundreds1 + (dv & hundreds_mask) + hundreds1
        mask |= hundreds_mask
    if maxlen >= 4:
        thousands1 = c3 & ~s4
        thousands_mask = thousands1 * 65535
        code += 13312 * thousands1 + (dv & thousands_mask) + thousands1
        mask |= thousands_mask
    if maxlen >= 5:
        tenk1 = c4 & ~s5
        tenk_mask = tenk1 * 65535
        code += 19968 * tenk1 + (dv & tenk_mask) + tenk1
        mask |= tenk_mask
    if maxlen >= 6:
        hunk1 = c5 & ~s6
        hunk_mask = hunk1 * 65535
        code += 26624 * hunk1 + (dv & hunk_mask) + hunk1
        mask |= hunk_mask
    if maxlen >= 7:
        mil1 = c6
        mil_mask = mil1 * 65535
        code += 33280 * mil1 + (dv & mil_mask) + mil1
        mask |= mil_mask
    code &= mask

    # Deleting zero bytes compacts the surviving code lanes.
    raw = code.to_bytes(2 * n, "little").translate(None, b"\x00")
    parts = build_parts(maxlen)

    if maxlen >= 5:
        # Counts of five or more digits are rare, so add table
        # entries only for the high-place codes that actually occur.
        lows = raw[0::2]
        highs = raw[1::2]
        marks = highs.translate(
            bytes(1 if i >= 175 else 0 for i in range(256))
        )
        pos = marks.find(b"\x01")
        while pos != -1:
            cp = (highs[pos] << 8) | lows[pos]
            if not parts[cp]:
                high = highs[pos]
                if high >= 227:
                    letter = high - 227
                    place = 6
                elif high >= 201:
                    letter = high - 201
                    place = 5
                else:
                    letter = high - 175
                    place = 4
                parts[cp] = bytes([97 + letter]) * (
                    (lows[pos] - 1) * 10 ** place
                )
            pos = marks.find(b"\x01", pos + 1)

    codes = memoryview(raw).cast("H")
    return b"".join(map(parts.__getitem__, codes))


def solve(data):
    if len(data) < 5000:
        return decode_small(data)
    return decode_large(data)


if __name__ == "__main__":
    name = os.listdir("/input")[0]
    with open("/input/" + name, "rb") as f:
        data = f.read()
    answer = solve(data)
    with open("/output/" + name[:-2] + "out", "wb") as f:
        f.write(answer)
        f.write(b"\n")
