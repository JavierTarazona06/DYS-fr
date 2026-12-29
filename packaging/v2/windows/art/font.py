"""Makes the two fonts of the installer: Windows draws its windows with TrueType, not with the WOFF2 of ui/fonts/.

    python packaging/v2/windows/art/font.py        needs `fonttools[woff]`; only when ui/fonts/lexend changes

Only the container and the name change. The new name keeps apart a Lexend that the computer may already have.
"""
from pathlib import Path
from shutil import copyfile

from fontTools.ttLib import TTFont

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[3] / "ui" / "fonts" / "lexend"
FAMILY = "DYS-fr Lexend"                     # the same as FontName in look.iss

for style in ("Regular", "Bold"):
    font = TTFont(SOURCE / f"Lexend-{style}.woff2")
    font.flavor = None
    names = {1: FAMILY, 2: style, 3: f"{FAMILY} {style}", 4: f"{FAMILY} {style}", 6: f"DYSfrLexend-{style}", 16: FAMILY, 17: style}
    for record in font["name"].names:
        if record.nameID in names:
            record.string = names[record.nameID]
    font.save(HERE / f"Lexend-{style}.ttf")
copyfile(SOURCE / "OFL.txt", HERE / "OFL.txt")
