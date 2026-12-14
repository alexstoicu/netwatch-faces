# netWatch faces

Three animated cyberpunk watch faces for the **ID208 Plus** fitness watch (platform `IDW13`, VeryFit app),
plus the tools that build them and a Windows uploader that sends them to the watch over Bluetooth.
No phone app needed.

Built in one night with an AI agent (Claude Code). The story:
[hacking a budget smartwatch into a cyberpunk HUD](https://xp.stoicscience.us/experiments/watch-faces.html).

| yellow HUD | cyber rain | neon grid |
|---|---|---|
| ![yellow HUD](faces/yellow-hud.gif) | ![cyber rain](faces/cyber-rain.gif) | ![neon grid](faces/neon-grid.gif) |
| `faces/w935.iwf.lz` · 484129 bytes unpacked | `faces/w920.iwf.lz` · 651040 | `faces/w921.iwf.lz` · 540542 |
| heartbeat trace, glitch + signature every 10 s | binary/hex rain behind see-through panels | synthwave sun, scrolling grid, burning flame |

The GIFs are rendered from the same frames that go to the watch.

## Use the faces

You need Windows 10/11 with Bluetooth LE and the ID208 Plus. Other IDO/VeryFit watches may use the
same format, but only the ID208 Plus was tested.

1. Build the uploader (one command, uses the C# compiler that ships with Visual Studio or its Build Tools):

   ```
   csc -nologo -out:upload_face.exe ^
     -r:"C:\Program Files (x86)\Windows Kits\10\UnionMetadata\10.0.19041.0\Windows.winmd" ^
     -r:C:\Windows\Microsoft.NET\Framework64\v4.0.30319\System.Runtime.WindowsRuntime.dll ^
     -r:"C:\Program Files (x86)\Reference Assemblies\Microsoft\Framework\.NETFramework\v4.7.2\Facades\System.Runtime.dll" ^
     -r:"C:\Program Files (x86)\Reference Assemblies\Microsoft\Framework\.NETFramework\v4.7.2\Facades\System.Runtime.InteropServices.WindowsRuntime.dll" ^
     uploader\upload_face.cs
   ```

2. Find your watch's Bluetooth address (for example with a BLE scanner app such as nRF Connect).
3. Turn **off** Bluetooth on your phone, so the watch is free, and wake the watch.
4. Upload a face (the last number is the unpacked size from the table above):

   ```
   upload_face.exe AA:BB:CC:DD:EE:FF faces\w935.iwf.lz 484129
   ```

5. Turn the phone's Bluetooth back on. The face shows up in the watch and in VeryFit.

Notes:
- The watch has about 1.8 MB for faces and needs some extra room while installing. Delete faces in VeryFit to make space.
- A face whose name is already on the watch is refused. Delete it first, or rebuild it under a new name.
- Faces live above the firmware. A bad face can't brick the watch; delete it in the app.

## Build or change the faces

Python 3 with Pillow (`pip install pillow`). The tools use Windows fonts (Bahnschrift, Consolas, MS Gothic).

```
python tools/build_yellow_anim.py out/yellow w935        # yellow HUD (set GLITCH=tear for the torn-time glitch)
python tools/build_anim.py matrix out/matrix w920 3      # cyber rain
python tools/build_anim.py neon   out/neon   w921 4      # neon grid
python tools/build_face.py out/static w902               # the static yellow face the others started from
```

Each build writes `<name>.iwf` (unpacked), `<name>.iwf.lz` (what you upload) and preview images/GIFs,
and prints the unpacked size to pass to the uploader.

How the format works: [docs/FORMAT.md](docs/FORMAT.md).

## Files

| Path | What |
|---|---|
| `tools/build_face.py` | static face builder, image encoder, container packer |
| `tools/build_anim.py` | frame-animated faces (cyber rain, neon grid) |
| `tools/build_yellow_anim.py` | yellow HUD: heartbeat animation + seconds-timer glitch |
| `tools/build_terminal.py`, `tools/yellow_fx.py` | shared drawing helpers and effect previews |
| `tools/iwfimg.py`, `tools/fastlz.py` | image decoder, FastLZ codec |
| `tools/btsnoop.py` | reads an Android Bluetooth HCI log, to study your own watch's traffic |
| `uploader/upload_face.cs` | Windows Bluetooth LE uploader |

## Disclaimer

Fan-made, for fun. Not affiliated with the watch maker, the VeryFit app, or any game the faces may remind you of.
Use at your own risk.

## License

MIT, see [LICENSE](LICENSE).
