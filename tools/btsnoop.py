import sys, struct

# Parse a btsnoop_hci.log, extract ATT writes/notifications, focus on vendor chars.
# btsnoop header: 'btsnoop\0' + u32 version + u32 datalink
def parse(path, want_handles=None):
    d = open(path,'rb').read()
    assert d[:8] == b'btsnoop\x00', "not a btsnoop file: %r" % d[:8]
    ver, dlt = struct.unpack_from('>II', d, 8)
    off = 16
    # HCI UART (H4) dlt=1002, HCI BSCP..., Linux Monitor dlt=2001. We handle H4(1002) & plain HCI(1001).
    recs = []
    while off + 24 <= len(d):
        olen, ilen, flags, drops, ts = struct.unpack_from('>IIIIq', d, off)
        off += 24
        pkt = d[off:off+ilen]; off += ilen
        if not pkt: continue
        recs.append((flags, ts, pkt))
    return ver, dlt, recs

def h4_split(pkt):
    # returns (hci_type, payload) ; H4: first byte is packet type 0x01 cmd,0x02 ACL,0x04 evt
    return pkt[0], pkt[1:]

def parse_acl(payload):
    if len(payload) < 4: return None
    handle_flags, dlen = struct.unpack_from('<HH', payload, 0)
    handle = handle_flags & 0x0fff
    pb = (handle_flags >> 12) & 0x3
    data = payload[4:4+dlen]
    return handle, pb, data

def parse_att(l2):
    # l2cap: len(2), cid(2), then ATT
    if len(l2) < 4: return None
    plen, cid = struct.unpack_from('<HH', l2, 0)
    if cid != 0x0004:  # ATT fixed CID
        return None
    att = l2[4:4+plen]
    if not att: return None
    return att[0], att[1:]  # opcode, params

ATT_OP = {0x12:'WriteReq',0x52:'WriteCmd',0x1b:'Notify',0x1d:'Indicate',0x13:'WriteRsp',0x0b:'ReadRsp'}

def main():
    path = sys.argv[1]
    ver, dlt, recs = parse(path)
    print(f"# btsnoop ver={ver} datalink={dlt} records={len(recs)}")
    # reassemble ACL by handle (handle continuation)
    frag = {}
    out = []
    for flags, ts, pkt in recs:
        t = pkt[0]
        if dlt == 1002:  # H4
            htype, pl = pkt[0], pkt[1:]
        else:
            htype, pl = pkt[0], pkt[1:]
        if htype != 0x02:  # ACL only
            continue
        acl = parse_acl(pl)
        if not acl: continue
        handle, pb, data = acl
        if pb == 0x01:  # continuation
            frag[handle] = frag.get(handle, b'') + data
            buf = frag[handle]
        else:
            buf = data
            frag[handle] = buf
        # need full l2cap: first 2 bytes = l2 length
        if len(buf) < 4: continue
        l2len = struct.unpack_from('<H', buf, 0)[0]
        if len(buf) - 4 < l2len:
            continue  # wait for more fragments
        att = parse_att(buf[:4+l2len])
        frag[handle] = b''
        if not att: continue
        op, params = att
        name = ATT_OP.get(op, hex(op))
        if op in (0x12,0x52):  # write: handle(2)+value
            if len(params) < 2: continue
            h = struct.unpack_from('<H', params, 0)[0]
            val = params[2:]
            out.append((ts, 'TX', name, h, val))
        elif op in (0x1b,0x1d):  # notify/indicate: handle(2)+value
            if len(params) < 2: continue
            h = struct.unpack_from('<H', params, 0)[0]
            val = params[2:]
            out.append((ts, 'RX', name, h, val))
    # print all ATT writes/notifies with handle + hex
    for ts, dirn, name, h, val in out:
        print(f"{dirn} h=0x{h:04x} {name:9} len={len(val):3} {val.hex()}")

if __name__ == '__main__':
    main()
