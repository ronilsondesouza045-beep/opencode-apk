#!/usr/bin/env python3
"""Generate opencode launcher icons from the dark 1024 avatar for all densities."""
import os
from PIL import Image, ImageDraw

BUILD = r'C:\Users\ronis\AppData\Local\Temp\opencode\apk-build'
SRC = r'C:\Users\ronis\Downloads\opencode-avatar-dark-1024.png'
RES = os.path.join(BUILD, 'dec', 'res')

DENSITIES = {
    'mdpi': 1.0,
    'hdpi': 1.5,
    'xhdpi': 2.0,
    'xxhdpi': 3.0,
    'xxxhdpi': 4.0,
}

def rounded_mask(size, radius_ratio=0.22):
    scale = 4
    big = size * scale
    mask = Image.new('L', (big, big), 0)
    d = ImageDraw.Draw(mask)
    r = int(big * radius_ratio)
    d.rounded_rectangle((0, 0, big - 1, big - 1), radius=r, fill=255)
    return mask.resize((size, size), Image.LANCZOS)

def circle_mask(size):
    scale = 4
    big = size * scale
    mask = Image.new('L', (big, big), 0)
    d = ImageDraw.Draw(mask)
    d.ellipse((0, 0, big - 1, big - 1), fill=255)
    return mask.resize((size, size), Image.LANCZOS)

def main():
    src = Image.open(SRC).convert('RGBA')
    assert src.size == (1024, 1024), src.size
    bg = src.getpixel((0, 0))
    print('avatar', src.size, 'corner rgba', bg)

    for name, k in DENSITIES.items():
        # Adaptive icon foreground: 108dp full-bleed avatar (launcher masks to safe viewport)
        fg_px = int(round(108 * k))
        fg = src.resize((fg_px, fg_px), Image.LANCZOS)
        fg_dir = os.path.join(RES, f'drawable-{name}')
        os.makedirs(fg_dir, exist_ok=True)
        fg_path = os.path.join(fg_dir, 'ic_foreground.png')
        fg.save(fg_path, 'PNG', optimize=True)

        # Legacy square/rounded launcher icons: 48dp baseline
        leg_px = int(round(48 * k))
        base = src.resize((leg_px, leg_px), Image.LANCZOS)
        sq = base.copy()
        sq.putalpha(rounded_mask(leg_px))
        mip_dir = os.path.join(RES, f'mipmap-{name}')
        sq.save(os.path.join(mip_dir, 'ic_launcher.png'), 'PNG', optimize=True)
        rd = base.copy()
        rd.putalpha(circle_mask(leg_px))
        rd.save(os.path.join(mip_dir, 'ic_launcher_round.png'), 'PNG', optimize=True)
        print(name, 'ic_foreground', fg_px, 'ic_launcher', leg_px)

if __name__ == '__main__':
    main()
