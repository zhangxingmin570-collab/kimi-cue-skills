#!/usr/bin/env python3
"""Render caller-provided static text panels. Requires existing Pillow.

This is a final PNG/layout overlay helper, not video tracking or a text-to-video
input generator. Text and facts must come from the current project.
"""
import argparse
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def render(input_path, output_path, spec, font_path):
    image = Image.open(input_path).convert("RGBA")
    layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    width, height = image.size
    if not isinstance(spec, list) or not spec:
        raise ValueError("overlay JSON must be a nonempty list")
    for item in spec:
        text = item["text"]
        x, y = int(item["x"]), int(item["y"])
        size = int(item.get("size", 36))
        if not isinstance(text, str) or not text.strip() or size <= 0:
            raise ValueError("text must be nonempty and font size positive")
        font = ImageFont.truetype(str(font_path), size)
        box = draw.multiline_textbbox((x, y), text, font=font, spacing=8)
        if min(box[0], box[1]) < 0 or box[2] > width or box[3] > height:
            raise ValueError(f"text outside image: {text!r}; wrap or resize it")
        padding = int(item.get("padding", 12))
        if padding < 0:
            raise ValueError("padding must not be negative")
        if item.get("panel", True):
            panel = (max(0,box[0]-padding), max(0,box[1]-padding),
                     min(width,box[2]+padding), min(height,box[3]+padding))
            draw.rectangle(panel, fill=(15, 18, 36, 200))
        draw.multiline_text((x,y), text, font=font,
                            fill=item.get("color", "white"), spacing=8)
    Image.alpha_composite(image, layer).save(output_path, format="PNG")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--spec", type=Path, required=True,
                        help="JSON list: text, x, y, optional size/color/panel/padding")
    parser.add_argument("--font", type=Path, required=True,
                        help="Existing font file with required glyph coverage")
    args = parser.parse_args()
    if args.output.exists() or args.input.resolve() == args.output.resolve():
        parser.error("output already exists or would overwrite input")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    render(args.input, args.output, json.loads(args.spec.read_text()), args.font)
    print(args.output)


if __name__ == "__main__":
    main()
