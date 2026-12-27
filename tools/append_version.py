#!/usr/bin/env python3
"""Append lunar-version.txt (versionCode from apktool.yml) to raw.apk for runtime update checks."""
import os, re, sys, zipfile

BUILD = r'C:\Users\ronis\AppData\Local\Temp\opencode\apk-build'
RAW = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BUILD, 'raw.apk')

txt = open(os.path.join(BUILD, 'dec', 'apktool.yml'), encoding='utf-8').read()
vc = int(re.search(r'versionCode:\s*(\d+)', txt).group(1))

# rebuild without a stale marker if raw.apk already had one
with zipfile.ZipFile(RAW, 'r') as z:
    names = z.namelist()
has_marker = 'lunar-version.txt' in names
if has_marker:
    tmp = RAW + '.tmp'
    with zipfile.ZipFile(RAW, 'r') as zin, zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            if info.filename == 'lunar-version.txt':
                continue
            zout.writestr(info, zin.read(info.filename))
    os.replace(tmp, RAW)

with zipfile.ZipFile(RAW, 'a', zipfile.ZIP_DEFLATED) as z:
    z.writestr('lunar-version.txt', (str(vc) + '\n').encode('ascii'))

with zipfile.ZipFile(RAW) as z:
    assert z.read('lunar-version.txt').decode().strip() == str(vc)
    assert z.testzip() is None
print('lunar-version.txt =', vc, '->', RAW, os.path.getsize(RAW), 'bytes', 'entries', len(z.namelist()))
