# Zoe Ruth Kloster & 9-Sisters Merch Print Production Specs

All artwork in this kit is 100% original Zoe branding (`advisory_only=True`, zero third-party trademarks) and sized to real 2026 commercial print templates.

## 1. Vector Print Masters Included Here (Infinite Resolution)

| File | Physical Size | Print Target | Vendor Specs |
|:---|:---|:---|:---|
| [`nine_sisters_sticker_sheet_4x6in.svg`](nine_sisters_sticker_sheet_4x6in.svg) | `4.0" x 6.0"` (`1200x1800` @ 300 DPI) | **9-Sisters Kiss-Cut Sticker Sheet** | Sticker Mule 4"x6" Sticker Sheets (matte vinyl, kiss-cut) |
| [`zoe_ruby_gem_sticker_3in.svg`](zoe_ruby_gem_sticker_3in.svg) | `3.0" x 3.0"` (`900x900` @ 300 DPI) | **Zoe Ruby GEM Die-Cut Vinyl Sticker** | Sticker Mule 3" Die-Cut Vinyl (thick matte weatherproof) |
| [`zoe_ruby_gem_button_1.25in.svg`](zoe_ruby_gem_button_1.25in.svg) | `1.629"` cutline (`1.25"` live face) | **Zoe Ruby GEM 1.25" Pinback Button** | Sticker Mule / Busy Beaver / PureButtons 1.25" Round Pinback |

## 2. 300-DPI Woven Iron-On Patch Masters (Generated Locally on Demand)

Run the generator to emit ready-to-upload 300-DPI PNGs (`1125x1125 px` = `3.5"` + `0.125"` bleed) for all 3 Zoe patches plus raster exports of the vector stickers & button:

```bash
python3 scripts/generate_sponsor_merch_kit.py --out-raster ./zoe-print-ready-merch
```

| Patch Title (Original Commercial Name) | Source Artwork | Recommended Spec |
|:---|:---|:---|
| **1984 Bauhaus GEM** | `assets/branding/patches/zoe-patch-bauhaus-gem-1984.jpg` | `3.5"` Woven Patch, merrowed edge, iron-on backing (Stadri / Patch Superstore) |
| **Skyward GEM Kite** | `assets/branding/patches/zoe-patch-ghibli-gem-kite.jpg` | `3.5"` Woven Patch, merrowed edge, iron-on backing |
| **Neurogarden Rose & GEM** | `assets/branding/patches/zoe-patch-neurogarden-prince.jpg` | `3.5"` Woven Patch, merrowed edge, iron-on backing |
