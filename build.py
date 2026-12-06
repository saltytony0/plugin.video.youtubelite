# -*- coding: utf-8 -*-
"""Pack the add-on into plugin.video.youtubelite.zip for Kodi.

Kodi installs an add-on from a zip whose single top-level folder is named
after the add-on id, so the folder plugin.video.youtubelite/ becomes the
zip's root and nothing else goes in.
"""

import os
import zipfile

ADDON_ID = 'plugin.video.youtubelite'
ROOT = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(ROOT, ADDON_ID)
TARGET = os.path.join(ROOT, ADDON_ID + '.zip')

SKIP_DIRS = {'__pycache__'}
SKIP_FILES = {'.DS_Store'}


def main():
    if not os.path.isdir(SOURCE):
        raise SystemExit('missing add-on folder: %s' % SOURCE)
    if os.path.exists(TARGET):
        os.remove(TARGET)
    added = 0
    with zipfile.ZipFile(TARGET, 'w', zipfile.ZIP_DEFLATED) as archive:
        for folder, dirs, files in os.walk(SOURCE):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for name in sorted(files):
                if name in SKIP_FILES or name.endswith('.pyc'):
                    continue
                path = os.path.join(folder, name)
                archive.write(path, os.path.relpath(path, ROOT))
                added += 1
    print('wrote %s (%d files)' % (TARGET, added))


if __name__ == '__main__':
    main()
