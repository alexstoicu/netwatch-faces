# ID208 Plus watch-face format (IDW13 "clouddial" v3)

Reverse-engineered from Android Bluetooth logs of the VeryFit app installing stock faces.

## Screen
240 x 284 pixels, rectangular with rounded corners.

## Upload file (`.iwf.lz`)
Repeated `[u32 big-endian compressed length][FastLZ block]`. Each block unpacks to at most 4096 bytes.
Joined together they form the `iwf` container.

## Container (`iwf`)
```
"iwf\0"  u16 version = 1  u16 count
count x { char name[32]; u32 offset; u32 size }    table of contents, 40 bytes each
data blobs
```
Resources: `iwf.json` (the face recipe), `font.json` (list of digit fonts), background, `preview.png`
(174 x 196), digit images (`<font>_0` .. `<font>_N`), animation frames (`anima_0` ..), hand images.

## Images ("RAW")
```
"RAW\0"  u16 width  u16 height  0x85  flag  00 00  u32 alpha_offset
pixels: RGB565, big-endian, width x height
flag 0x66: a 4-bit alpha plane follows at alpha_offset, each row padded to a whole byte
flag 0x00: no alpha (backgrounds, previews)
```

## Face recipe (`iwf.json`)
Top level: `name`, `deviceId` "IDW13", `preview`, `bkground`, `item` (list of widgets, drawn in order).

Widget types seen so far:

| type | notes |
|---|---|
| `time` | HH:MM, font with 11 glyphs (10 = colon) |
| `hour`, `min`, `hourhi`, `hourlo`, `minhi`, `minlo` | separate parts of the time |
| `second` | 2-digit seconds; draws the tens glyph, then the ones glyph |
| `day`, `month`, `week`, `date` | date parts; month/week use named images (`month_en_dec`, `week_en_sat`) |
| `step`, `calorie`, `distance`, `heartrate`, `battery`, `weather` | numbers; distance glyph 10 = `.`, battery glyph 10 = `%`, weather glyphs 10-12 = `-`, `°C`, `°F` |
| `units` | fixed unit image (`units_unit_km`, `_mi`, `_bpm`) |
| `gradient` (content `battery`) | picks one of 11 images by battery level |
| `icon` | static image |
| `anima` | frame animation: `frame` count, `time` = length of the whole loop in ms |
| `watch` | analog hands: hour, minute, second images with pivot points |

## Things learned the hard way
- `anima.time` is the whole loop, not one frame. The watch redraws about 2-3 times per second.
- A font's glyph height comes from its glyphs: blank glyphs must be as tall as the real ones.
- `second` as a timer: make glyphs 0-8 blank and glyph 9 a picture, and it shows for one second every ten.
- The watch refuses a face whose name it already has.
- About 1.8 MB is free for faces; installing needs extra headroom beyond the file size.

## Upload protocol
See the header of `uploader/upload_face.cs`.
