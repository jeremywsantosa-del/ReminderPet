"""Draw ReminderPet's logo, reminderpet/assets/ReminderPet.ico, from the Gaze 3D pet.

The .ico is the exe's icon (build.ps1 passes it to PyInstaller) and the icon of
desktop shortcuts. Change LOGO_LOOK below and run this again to change the logo:

    .\.venv\Scripts\python.exe tools\make_icon.py
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QBuffer, QIODevice  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage  # noqa: E402

from reminderpet.avatar import normalize_look, pose_pixmap  # noqa: E402

# An orange pentagon with shining eyes, matching the app's orange accent.
# Every part must be one of the choices the customizer offers.
LOGO_LOOK = {
    "seed": "reminderpet-logo",
    "shape": "pentagon",
    "eyes": "shine",
    "body_color": "#fbb271",
    "side_color": "#000000",
    "facing": "left",
    "turn": "slight",
    "ink_color": "#0f172a",
    "glint_color": "#ffffff",
}
# Every size Windows asks for, from the taskbar's small icons to large desktop icons.
SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)
OUTPUT = ROOT / "reminderpet" / "assets" / "ReminderPet.ico"


def icon_image(size: int, look: dict) -> bytes:
    """One size of the icon. Each is drawn from the vector design, so small icons
    stay sharp. Windows reads PNG data reliably only at 256 px, so smaller sizes
    are stored the classic way: a 32-bit bitmap with an alpha channel."""
    image = pose_pixmap(look, look["eyes"], look["turn"], look["facing"], size, 1.0).toImage()
    image = image.convertToFormat(QImage.Format.Format_ARGB32)
    if size >= 256:
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, "PNG")
        return bytes(buffer.data())
    # BITMAPINFOHEADER; the height counts the colour rows plus the mask rows.
    header = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, 0, 0, 0, 0, 0)
    # Rows go bottom to top; ARGB32 is stored as B, G, R, A bytes, as Windows wants.
    rows = b"".join(bytes(image.constScanLine(y))[: size * 4] for y in reversed(range(size)))
    mask_row = ((size + 31) // 32) * 4  # the 1-bit mask is unused (alpha wins), but required
    return header + rows + bytes(mask_row * size)


def write_ico(path: Path, images: list[tuple[int, bytes]]) -> None:
    """An .ico file with one image per size."""
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = len(header) + 16 * len(images)
    entries, data = b"", b""
    for size, png in images:
        side = 0 if size >= 256 else size  # 0 means 256 in an icon directory
        entries += struct.pack("<BBBBHHII", side, side, 0, 0, 1, 32, len(png), offset)
        offset += len(png)
        data += png
    path.write_bytes(header + entries + data)


def main() -> None:
    look = normalize_look(LOGO_LOOK)
    if look != LOGO_LOOK:
        raise SystemExit(f"LOGO_LOOK has a part the pet can't use: {look}")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    write_ico(OUTPUT, [(size, icon_image(size, look)) for size in SIZES])
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    app = QGuiApplication(sys.argv)  # Qt needs one to draw
    main()
