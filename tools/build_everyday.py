#!/usr/bin/env python3
"""Build the "Everyday" decks: common birds, plants, insects, clouds, surf and rips, dangers and signs.

The words are written by hand for FieldGuide in tools/data/everyday/*.csv, one file per deck:
  name, subtitle, badge   what the card says at the top
  clues                   what to look for (Quiz mode shows this without the name)
  notes                   the longer text, including first aid and safety advice
  source                  the link on the card
  image                   where the picture comes from:
      pack                reuse the photo of the card with this scientific name (subtitle)
                          in the Melbourne decks made by build_nature.py
      draw:<key>          a drawing from tools/everyday_drawings.py, saved as an SVG
      inat:<photo id>.<ext>|<licence>|<credit>   an iNaturalist photo
      File:<name>         a file on Wikimedia Commons (licence and author are looked up)

Only CC0, CC BY, CC BY-SA and public domain pictures are accepted. Run build_index.py afterwards.

Usage:  python3 tools/build_everyday.py [--out data/packs]
"""
import argparse
import csv
import glob
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from everyday_drawings import DRAWINGS  # noqa: E402
from fgnet import get_json  # noqa: E402

DATA = os.path.join(HERE, "data", "everyday")
COMMONS = "https://commons.wikimedia.org/w/api.php"
OK_LICENCE = re.compile(r"^(CC0|CC BY(-SA)? \d|Public domain)", re.I)
MELBOURNE = "Melbourne and south-east Australia"

# csv name: (title, icon, colour, category, region, description)
DECKS = {
    "birds": ("Everyday Birds", "🐦", "#0284c7", "Everyday", MELBOURNE,
              "The birds you are most likely to meet in Melbourne's streets, gardens, parks and beaches, with the "
              "clue that settles each one."),
    "plants": ("Everyday Plants", "🌿", "#16a34a", "Everyday", MELBOURNE,
               "Common street trees, park trees, garden natives and lawn weeds, and how to tell them apart."),
    "insects": ("Everyday Insects & Minibeasts", "🐞", "#ca8a04", "Everyday", MELBOURNE,
                "Bees, beetles, butterflies, spiders and other small animals found around the house and garden."),
    "clouds": ("Clouds & What They Mean", "☁️", "#64748b", "Everyday", "",
               "The main cloud types and some special ones, with what each says about the weather to come."),
    "surf": ("Surf, Rips & Beach Flags", "🌊", "#0891b2", "Safety", "Australian beaches",
             "Types of waves, how to spot a rip, and what the flags mean. Drawings, simplified. Learning these does "
             "not replace swimming between the red and yellow flags."),
    "wildlife": ("Dangerous Wildlife", "🐍", "#dc2626", "Safety", "Australia, mostly the south-east",
                 "Snakes, spiders, insects and sea life that bite or sting, a few lookalikes, and first aid. In an "
                 "emergency call 000. Poisons Information Centre: 13 11 26."),
    "poison": ("Poisonous Plants & Fungi", "☠️", "#7c3aed", "Safety", MELBOURNE,
               "Garden plants, weeds and mushrooms that can harm people. Never use a flashcard to decide if "
               "something is safe to eat. Poisons Information Centre: 13 11 26."),
    "signs": ("Warning Signs & Symbols", "⚠️", "#ea580c", "Safety", "Australia",
              "Fire danger ratings, emergency warning levels, chemical label symbols and safety signs."),
}


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower().replace("'", "")).strip("-")


def read_deck(key):
    with open(os.path.join(DATA, key + ".csv"), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def pack_photos(packs_dir):
    """Scientific name -> picture fields, from the Melbourne decks build_nature.py made."""
    out = {}
    for path in sorted(glob.glob(os.path.join(packs_dir, "deck-mel-*.json"))):
        with open(path, encoding="utf-8") as f:
            for c in json.load(f)["cards"]:
                if c.get("imageSource"):
                    out.setdefault(c["subtitle"], {
                        **{k: c[k] for k in ("imageUrl", "imageCredit", "imageLicense", "imageSource")},
                        "sourceUrl": c["sourceUrl"]})
    return out


def commons_photos(titles):
    """File title -> picture fields. Fails if a file is missing or its licence is not open."""
    out, titles = {}, sorted(set(titles))
    for i in range(0, len(titles), 40):
        r = get_json(COMMONS, {
            "action": "query", "format": "json", "formatversion": 2, "titles": "|".join(titles[i:i + 40]),
            "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": 960,
            "iiextmetadatafilter": "LicenseShortName|Artist"})
        for p in r["query"]["pages"]:
            if "imageinfo" not in p:
                raise SystemExit(f"Not on Commons: {p['title']}")
            info = p["imageinfo"][0]
            meta = info.get("extmetadata") or {}
            licence = meta.get("LicenseShortName", {}).get("value", "")
            if not OK_LICENCE.match(licence):
                raise SystemExit(f"Licence '{licence}' is not allowed: {p['title']}")
            author = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value", "")))).strip()
            author = re.sub(r"^(.+?)\1$", r"\1", author)  # Commons repeats "Unknown author"
            out[p["title"]] = {
                "imageUrl": info["thumburl"].split("?")[0].replace("//thumb.wikimedia.org/", "//upload.wikimedia.org/"),
                "imageCredit": f"{author[:120] or 'Unknown author'}, {licence} via Wikimedia Commons",
                "imageLicense": licence,
                "imageSource": info["descriptionurl"],
            }
    return out


def inat_photo(spec):
    file, licence, credit = spec.split("|")
    if not OK_LICENCE.match(licence + " 4"):
        raise SystemExit(f"Licence '{licence}' is not allowed: {spec}")
    return {"imageUrl": f"https://inaturalist-open-data.s3.amazonaws.com/photos/{file.replace('.', '/large.')}",
            "imageCredit": credit, "imageLicense": licence,
            "imageSource": f"https://www.inaturalist.org/photos/{file.split('.')[0]}"}


def build(packs_dir):
    decks = {key: read_deck(key) for key in DECKS}
    images = [row["image"] for rows in decks.values() for row in rows]
    commons = commons_photos([i for i in images if i.startswith("File:")])
    reuse = pack_photos(packs_dir)

    for key, (title, icon, color, category, region, description) in DECKS.items():
        cards = []
        for row in decks[key]:
            image, source = row["image"], row["source"]
            card = {"id": f"everyday-{key}-{slug(row['name'])}", "name": row["name"], "subtitle": row["subtitle"],
                    "badge": row["badge"], "description": row["notes"], "keyFeatures": row["clues"]}
            if image == "pack":
                photo = dict(reuse[row["subtitle"]])
                source = source or photo.pop("sourceUrl")
                photo.pop("sourceUrl", None)
            elif image.startswith("draw:"):
                name = image[5:]
                rel = f"everyday/{key}/{slug(row['name'])}.svg"
                os.makedirs(os.path.dirname(os.path.join(packs_dir, rel)), exist_ok=True)
                with open(os.path.join(packs_dir, rel), "w", encoding="utf-8") as f:
                    f.write(DRAWINGS[name]())
                photo = {"imageUrl": f"data/packs/{rel}", "imageCredit": "Drawn for FieldGuide, simplified",
                         "imageLicense": "MIT"}
            elif image.startswith("inat:"):
                photo = inat_photo(image[5:])
            else:
                photo = commons[image]
            # Never swap in a guessed Wikipedia photo: the wrong picture on a safety card could hurt someone.
            cards.append({**card, "sourceUrl": source, **photo, "noAutoImage": True})
        deck = {"id": f"deck-everyday-{key}", "title": title, "category": category, "icon": icon, "color": color,
                "description": description, "region": region,
                "attribution": "Text written for FieldGuide. Picture credits and licences are on each card.",
                "cards": cards}
        with open(os.path.join(packs_dir, f"deck-everyday-{key}.json"), "w", encoding="utf-8") as f:
            json.dump(deck, f, ensure_ascii=False, indent=1)
        print(f"{title}: {len(cards)} cards")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "..", "data", "packs"))
    build(ap.parse_args().out)
