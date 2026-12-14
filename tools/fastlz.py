"""FastLZ level 1 + level 2 decompress and a correct level-1 compressor. Pure Python."""

def decompress(data):
    level = (data[0] >> 5) + 1
    if level == 1: return _d1(data)
    if level == 2: return _d2(data)
    raise ValueError("bad level %d" % level)

def _d1(data):
    ip = 0; L = len(data); op = bytearray()
    ctrl = data[ip] & 31; ip += 1
    loop = True
    while loop:
        if ctrl >= 32:
            length = (ctrl >> 5) - 1
            ofs = (ctrl & 31) << 8
            if length == 6:
                length += data[ip]; ip += 1
            ofs += data[ip]; ip += 1
            ref = len(op) - ofs - 1
            if ip < L: ctrl = data[ip]; ip += 1
            else: loop = False
            for _ in range(length + 3):
                op.append(op[ref]); ref += 1
        else:
            cnt = ctrl + 1
            op += data[ip:ip+cnt]; ip += cnt
            if ip < L: ctrl = data[ip]; ip += 1
            else: loop = False
    return bytes(op)

def _d2(data):
    ip = 0; L = len(data); op = bytearray()
    ctrl = data[ip] & 31; ip += 1
    loop = True
    while loop:
        if ctrl >= 32:
            length = (ctrl >> 5) - 1
            ofs = (ctrl & 31) << 8
            if length == 6:
                while True:
                    code = data[ip]; ip += 1
                    length += code
                    if code != 255: break
            code = data[ip]; ip += 1
            ref = len(op) - ofs - code          # ofs still == (ctrl&31)<<8 here
            if code == 255 and ofs == (31 << 8):
                ofs2 = data[ip] << 8; ip += 1
                ofs2 += data[ip]; ip += 1
                ref = len(op) - ofs2 - 8191     # MAX_L2_DISTANCE
            if ip < L: ctrl = data[ip]; ip += 1
            else: loop = False
            ref -= 1
            for _ in range(length + 3):
                op.append(op[ref]); ref += 1
        else:
            cnt = ctrl + 1
            op += data[ip:ip+cnt]; ip += cnt
            if ip < L: ctrl = data[ip]; ip += 1
            else: loop = False
    return bytes(op)

# ---- Level-1 compressor (greedy hash chain). Produces standard FastLZ1 output. ----
MAX_COPY = 32
MAX_LEN = 264            # 256 + 8
MAX_DISTANCE = 8192

def _hash(data, i):
    v = (data[i] << 16) | (data[i+1] << 8) | data[i+2]
    return ((v * 2654435761) >> 20) & (8192 - 1)

def _emit_lits(out, data, start, end):
    i = start
    while i < end:
        run = min(MAX_COPY, end - i)
        out.append(run - 1)
        out += data[i:i+run]
        i += run

def compress(data):
    n = len(data)
    if n < 4:
        out = bytearray([n-1]); out += data; return bytes(out)
    out = bytearray()
    htab = [0] * 8192
    anchor = 0
    ip_limit = n - 12
    ip = 2
    while ip < ip_limit:
        h = _hash(data, ip)
        ref = htab[h]
        htab[h] = ip
        dist = ip - ref
        if (dist == 0 or dist >= MAX_DISTANCE or
            data[ref] != data[ip] or data[ref+1] != data[ip+1] or data[ref+2] != data[ip+2]):
            ip += 1
            continue
        # match found; emit pending literals
        _emit_lits(out, data, anchor, ip)
        # determine match length
        maxlen = min(MAX_LEN, n - ip)
        l = 3
        while l < maxlen and data[ref + l] == data[ip + l]:
            l += 1
        d = dist - 1
        # emit match: FastLZ1.  decoder: length=(ctrl>>5)-1; copy=length+3 => top3 = L-2
        top3 = l - 2
        if top3 < 7:                     # L <= 8
            out.append((top3 << 5) | (d >> 8))
            out.append(d & 0xff)
        else:                            # extended: top3=7, ext byte = L-9
            out.append((7 << 5) | (d >> 8))
            out.append((l - 9) & 0xff)
            out.append(d & 0xff)
        ip += l
        anchor = ip
        # refresh hashes a bit
        if ip < ip_limit:
            htab[_hash(data, ip-1)] = ip-1
    _emit_lits(out, data, anchor, n)
    return bytes(out)
