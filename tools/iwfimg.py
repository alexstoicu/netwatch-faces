"""Decode/encode ID208 'RAW' images. Pixels RGB565 big-endian; optional 4-bit alpha plane, rows padded to bytes."""
import struct
from PIL import Image
def decode(b):
    w,h=struct.unpack('<HH',b[4:8]); flag=b[9]; aoff=struct.unpack('<I',b[12:16])[0]
    im=Image.new('RGBA',(w,h)); px=[]; rb=(w+1)//2
    for y in range(h):
        for x in range(w):
            k=y*w+x; v=(b[16+2*k]<<8)|b[17+2*k]
            a=255
            if flag==0x66:
                ab=b[16+aoff+y*rb+x//2]; a=((ab>>4) if x%2==0 else (ab&15))*17
            px.append(((v>>11)<<3,((v>>5)&63)<<2,(v&31)<<3,a))
    im.putdata(px); return im
