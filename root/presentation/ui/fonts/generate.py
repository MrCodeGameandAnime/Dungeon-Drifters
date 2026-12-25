"""Generate portable U1 font tables and white RGBA coverage atlases.

Requires fonttools==4.55.3 and Pillow==10.4.0. No network access.
"""

import argparse
import hashlib
import io
import json
import unicodedata
from pathlib import Path

import fontTools
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
import PIL
from PIL import Image, ImageFont, features


ROOT = Path(__file__).resolve().parent
SOURCE_REVISION = "ba5b6e57f9ba58c967fbe54dafb5eaa12fcc77c9"
RASTER_EM = 32
PAGE_WIDTH = 1024
PADDING = 2
FACES = (
    ("gelasio_regular", "Gelasio-Variable.ttf", 400),
    ("gelasio_bold", "Gelasio-Variable.ttf", 700),
    ("noto_sans_regular", "NotoSans-Variable.ttf", 400),
    ("noto_sans_bold", "NotoSans-Variable.ttf", 700),
)
CODEPOINTS = sorted(
    cp for cp in set(
        list(range(0x20, 0x7F))
        + list(range(0xA0, 0x180))
        + list(range(0x2000, 0x2070))
        + list(range(0x2190, 0x219A))
        + [0x2212, 0x2713, 0xFFFD]
    )
    if unicodedata.category(chr(cp))[0] != "C" and cp != 0xAD
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def static_font(path, weight):
    font = TTFont(path, recalcTimestamp=False)
    axes = {axis.axisTag: axis.defaultValue for axis in font["fvar"].axes}
    axes["wght"] = weight
    return instantiateVariableFont(font, axes, inplace=True, optimize=True)


def kern_lookups(font, supported):
    """Only the default Latin language's kern feature, not discretionary shaping."""
    if "GPOS" not in font:
        return []
    table = font["GPOS"].table
    scripts = {r.ScriptTag: r.Script for r in table.ScriptList.ScriptRecord}
    script = scripts.get("latn", scripts.get("DFLT"))
    if not script or not script.DefaultLangSys:
        return []
    lang = script.DefaultLangSys
    features_used = list(lang.FeatureIndex)
    if lang.ReqFeatureIndex != 0xFFFF:
        features_used.append(lang.ReqFeatureIndex)
    indices = []
    for index in features_used:
        feature = table.FeatureList.FeatureRecord[index]
        if feature.FeatureTag == "kern":
            indices.extend(feature.Feature.LookupListIndex)
    result = []
    for i in dict.fromkeys(indices):
        lookup = table.LookupList.Lookup[i]
        if lookup.LookupType == 8:
            # Noto's contextual kern adjusts combining marks. It cannot match
            # our repertoire if any required coverage is absent.
            impossible = all(
                sub.Format == 3 and any(
                    not supported.intersection(coverage.glyphs)
                    for coverage in (sub.BacktrackCoverage + sub.InputCoverage + sub.LookAheadCoverage)
                )
                for sub in lookup.SubTable
            )
            if impossible:
                continue
            raise ValueError("Contextual kern requires a shaping engine")
        result.append(lookup)
    return result


def x_advance(record):
    if record is None:
        return 0
    for name, value in vars(record).items():
        if name != "XAdvance" and value:
            raise ValueError("Unsupported positioning in Latin kern: " + name)
    return getattr(record, "XAdvance", 0)


def pair_lookup(lookup):
    """Return a callable for the first matching pair subtable in a lookup."""
    subtables = []
    for sub in lookup.SubTable:
        if lookup.LookupType == 9:
            if sub.ExtensionLookupType != 2:
                raise ValueError("Unexpected extension in kern feature")
            sub = sub.ExtSubTable
        elif lookup.LookupType != 2:
            raise ValueError("Unexpected lookup type in kern feature")
        coverage = set(sub.Coverage.glyphs)
        if sub.Format == 1:
            pairs = {}
            for first, pair_set in zip(sub.Coverage.glyphs, sub.PairSet):
                for pair in pair_set.PairValueRecord:
                    if x_advance(pair.Value2):
                        raise ValueError("Second-glyph advance is unsupported")
                    pairs[first, pair.SecondGlyph] = x_advance(pair.Value1)
            subtables.append(("pairs", pairs))
        elif sub.Format == 2:
            values = []
            for row in sub.Class1Record:
                values.append([])
                for pair in row.Class2Record:
                    if x_advance(pair.Value2):
                        raise ValueError("Second-glyph advance is unsupported")
                    values[-1].append(x_advance(pair.Value1))
            subtables.append((
                "classes", (coverage, sub.ClassDef1.classDefs, sub.ClassDef2.classDefs, values)
            ))
        else:
            raise ValueError("Unsupported PairPos format")

    def get(first, second):
        for kind, data in subtables:
            if kind == "pairs":
                if (first, second) in data:
                    return data[first, second]
            else:
                coverage, classes1, classes2, values = data
                if first in coverage:
                    return values[classes1.get(first, 0)][classes2.get(second, 0)]
        return 0

    return get


def make_face(name, source, weight):
    font = static_font(ROOT / source, weight)
    cmap = font.getBestCmap()
    mapping = [(cp, cmap[cp]) for cp in CODEPOINTS if cp in cmap]
    if 0x3F not in cmap:
        raise ValueError("Font must provide a replacement question mark")
    font_bytes = io.BytesIO()
    font.save(font_bytes, reorderTables=True)
    font_bytes.seek(0)
    raster = ImageFont.truetype(font_bytes, RASTER_EM, layout_engine=ImageFont.Layout.BASIC)

    glyphs = []
    masks = []
    x, y, row_height = PADDING, PADDING, 0
    for cp, glyph_name in mapping:
        mask, offset = raster.getmask2(chr(cp), mode="L", anchor="ls")
        width, height = mask.size
        box = None
        if width and height:
            image = Image.frombytes("L", mask.size, bytes(mask))
            box = image.getbbox()
        gx = gy = gw = gh = ox = oy = 0
        if box:
            image = image.crop(box)
            gw, gh = image.size
            ox, oy = offset[0] + box[0], offset[1] + box[1]
            if gw + PADDING * 2 > PAGE_WIDTH:
                raise ValueError("Glyph too wide")
            if x + gw + PADDING > PAGE_WIDTH:
                x, y, row_height = PADDING, y + row_height + PADDING, 0
            gx, gy = x, y
            masks.append((gx, gy, image))
            x += gw + PADDING * 2
            row_height = max(row_height, gh + PADDING)
        advance = font["hmtx"].metrics[glyph_name][0]
        glyphs.append((cp, advance, ox, oy, gx, gy, gw, gh))

    page_height = 1
    while page_height < y + row_height + PADDING:
        page_height *= 2
    alpha = Image.new("L", (PAGE_WIDTH, page_height), 0)
    for gx, gy, image in masks:
        alpha.paste(image, (gx, gy))
    page = Image.new("RGBA", alpha.size, (255, 255, 255, 0))
    page.putalpha(alpha)
    png = io.BytesIO()
    page.save(png, format="PNG", compress_level=9)

    lookups = [
        pair_lookup(lookup) for lookup in kern_lookups(font, {name for _, name in mapping})
    ]
    kern = []
    for cp1, first in mapping:
        for cp2, second in mapping:
            advance = sum(lookup(first, second) for lookup in lookups)
            if advance:
                kern.append(((cp1 << 21) | cp2, advance))
    hhea = font["hhea"]
    return {
        "name": name, "source": source, "weight": weight,
        "units_per_em": font["head"].unitsPerEm, "raster_em": RASTER_EM,
        "ascent": hhea.ascent, "descent": hhea.descent, "line_gap": hhea.lineGap,
        "width": PAGE_WIDTH, "height": page_height, "glyphs": glyphs, "kern": kern,
        "missing": [cp for cp in CODEPOINTS if cp not in cmap],
        "png": png.getvalue(),
    }


def generate():
    faces = [make_face(*face) for face in FACES]
    lines = [
        "// Generated by generate.py. Do not edit.",
        "#pragma once", '#include "font_types.h"', "",
        "namespace dd::ui::font {", "",
    ]
    outputs = {}
    manifest = {
        "schema": 1, "raster_em": RASTER_EM,
        "generator": {
            "fonttools": fontTools.__version__, "pillow": PIL.__version__,
            "freetype": features.version("freetype2"),
        },
        "sources": {
            source: sha256((ROOT / source).read_bytes())
            for source in sorted({face[1] for face in FACES})
        },
        "faces": {},
    }
    manifest["source_revision"] = SOURCE_REVISION
    manifest["licenses"] = {
        name: sha256((ROOT / name).read_bytes())
        for name in ("OFL-Gelasio.txt", "OFL-NotoSans.txt")
    }
    for face_id, face in enumerate(faces):
        name = face["name"]
        atlas = name + ".png"
        outputs[atlas] = face["png"]
        lines.append("inline constexpr Glyph " + name + "_glyphs[] = {")
        for glyph in face["glyphs"]:
            lines.append("    {" + ", ".join(str(n) for n in glyph) + "},")
        lines.append("};")
        lines.append("inline constexpr KernPair " + name + "_kern[] = {")
        if not face["kern"]:
            lines.append("    {0ULL, 0}, // Sentinel; kern_count is zero.")
        for key, advance in face["kern"]:
            lines.append("    {" + str(key) + "ULL, " + str(advance) + "},")
        lines.extend([
            "};",
            "inline constexpr Face " + name + " = {",
            "    FaceId::" + name + ",",
            '    "' + name + '", "' + atlas + '",',
            "    " + ", ".join(str(face[k]) for k in (
                "units_per_em", "raster_em", "width", "height", "ascent", "descent", "line_gap"
            )) + ",",
            "    " + name + "_glyphs, sizeof(" + name + "_glyphs) / sizeof(Glyph),",
            "    " + name + "_kern, " + str(len(face["kern"])),
            "};", "",
        ])
        manifest["faces"][name] = {
            k: face[k] for k in (
                "source", "weight", "units_per_em", "raster_em", "ascent", "descent",
                "line_gap", "width", "height", "missing"
            )
        }
        manifest["faces"][name].update({
            "id": face_id, "atlas": atlas, "sha256": sha256(face["png"]),
            "glyph_count": len(face["glyphs"]), "kern_count": len(face["kern"]),
        })
    lines.append("inline constexpr const Face* face_for(FaceId id) {")
    lines.append("    switch (id) {")
    for face in faces:
        name = face["name"]
        lines.append("    case FaceId::" + name + ": return &" + name + ";")
    lines.extend(["    }", "    return nullptr;", "}", "", "} // namespace dd::ui::font", ""])
    outputs["font_metrics.h"] = "\n".join(lines).encode("ascii")
    manifest["metrics_sha256"] = sha256(outputs["font_metrics.h"])
    outputs["font_manifest.json"] = (
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    ).encode("ascii")
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare without writing")
    args = parser.parse_args()
    if (fontTools.__version__, PIL.__version__, features.version("freetype2")) != (
        "4.55.3", "10.4.0", "2.13.2"
    ):
        parser.exit(1, "Use fonttools 4.55.3, Pillow 10.4.0, FreeType 2.13.2.\n")
    outputs = generate()
    different = []
    for name, data in outputs.items():
        path = ROOT / name
        if args.check:
            if not path.exists() or path.read_bytes() != data:
                different.append(name)
        else:
            path.write_bytes(data)
    if different:
        parser.exit(1, "Different generated files: " + ", ".join(different) + "\n")
    print("Font outputs " + ("verified." if args.check else "generated."))


if __name__ == "__main__":
    main()
