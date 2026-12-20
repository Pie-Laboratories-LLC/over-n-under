#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pie Laboratories LLC
"""A folder, zipped for Windows: its names flagged UTF-8.

    zip.py <folder> <out.zip>

Windows' Extract All reads a name as UTF-8 only if the zip says so (general purpose bit 11); otherwise it decodes it
with the old DOS code page -- `château.json` comes out as `ch├óteau.json`, and the game can't find it. Info-ZIP's zip
and macOS's ditto don't set the flag; Python's zipfile does, for any name that isn't ASCII.

The entries are in a fixed order, with a fixed date: the same files make the same zip.
"""

import os
import sys
import zipfile

# zip's earliest date: a fixed one, so the zip depends only on the files
DATE = (1980, 1, 1, 0, 0, 0)


def main():
    if len(sys.argv) != 3:
        sys.exit("usage: zip.py <folder> <out.zip>")
    dossier, sortie = os.path.normpath(sys.argv[1]), sys.argv[2]
    parent = os.path.dirname(dossier)
    chemins = []
    for racine, sous, fichiers in os.walk(dossier):
        sous.sort()
        for f in sorted(fichiers):
            chemins.append(os.path.join(racine, f))
    with zipfile.ZipFile(sortie, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for chemin in chemins:
            nom = os.path.relpath(chemin, parent).replace(os.sep, "/")
            info = zipfile.ZipInfo(nom, DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o755 if os.access(chemin, os.X_OK) else 0o644) << 16
            with open(chemin, "rb") as f:
                z.writestr(info, f.read())
    print(f"{sortie}: {len(chemins)} files")


if __name__ == "__main__":
    main()
