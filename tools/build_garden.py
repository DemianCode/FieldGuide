#!/usr/bin/env python3
"""Build the Melbourne indigenous garden plant decks from the existing nature decks.

What it does
  1. Reads tools/data/mel-garden-plants.csv: one row per plant, picked because at least
     3 of the 10 council planting guides below recommend it for home gardens.
  2. Finds each plant's card in the Melbourne plant decks that build_nature.py already
     made (same photo, credit, licence and Wikipedia text), matching on the scientific
     name, or on repo_name where iNaturalist uses a different name for the same plant.
     A plant with no card there can have a hand-made one in
     tools/data/mel-garden-extra-cards.json (used only when the plant decks have none).
  3. Gives the card the common name the guides use, a badge for its garden role
     (Tree, Large shrub, Groundcover, Grass...) and a line saying which guides list it.
  4. Writes three decks: trees, shrubs, and groundcovers / grasses / lilies / climbers.

It needs no network. Run build_nature.py first if the plant decks are missing, and
build_index.py afterwards. Plants in the CSV that have no card yet are listed at the end
and left out, so add them to the plant decks first if you want them included.

Usage:  python3 tools/build_garden.py [--out data/packs]
"""
import argparse
import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PICKS = os.path.join(HERE, "data", "mel-garden-plants.csv")
EXTRA_CARDS = os.path.join(HERE, "data", "mel-garden-extra-cards.json")

# The plant decks to take cards from (made by build_nature.py).
SOURCE_DECKS = [
    "deck-mel-trees", "deck-mel-shrubs", "deck-mel-wildflowers", "deck-mel-grasses-ferns",
]

# The council guides behind the picks. The code is what the CSV's "guides" column uses.
GUIDES = {
    "MB": "Merri-bek (Gardening with Indigenous Plants in Merri-bek)",
    "DA": "Darebin (Gardens for Wildlife: Plants for Wildlife, 2024)",
    "WH": "Whittlesea (Your Indigenous Garden)",
    "NI": "Nillumbik (Live Local Plant Local, Edendale)",
    "ME": "Melton (Gardens for Wildlife Melton)",
    "FR": "Frankston (Frankston Indigenous Plant Guide)",
    "CC": "Casey and Cardinia (Indigenous Plant Guide, Royal Botanic Gardens Cranbourne)",
    "MO": "Monash (Monash Gardens for Wildlife)",
    "KN": "Knox (Gardens for Wildlife booklet)",
    "WT": "Whitehorse (Gardens for Wildlife Garden Guide)",
}
SHORT_NAMES = {
    "MB": "Merri-bek", "DA": "Darebin", "WH": "Whittlesea", "NI": "Nillumbik", "ME": "Melton",
    "FR": "Frankston", "CC": "Casey-Cardinia", "MO": "Monash", "KN": "Knox", "WT": "Whitehorse",
}

DECKS = {
    "trees": ("deck-mel-garden-trees", "Melbourne Garden Natives: Trees", "🌳", "#15803d",
              "Local indigenous trees that Melbourne councils recommend for home gardens."),
    "shrubs": ("deck-mel-garden-shrubs", "Melbourne Garden Natives: Shrubs", "🌿", "#4d7c0f",
               "Local indigenous shrubs that Melbourne councils recommend for home gardens."),
    "ground": ("deck-mel-garden-groundcovers", "Melbourne Garden Natives: Groundcovers & Grasses", "🌼",
               "#ca8a04",
               "Local indigenous groundcovers, grasses, lilies and climbers that Melbourne councils "
               "recommend for home gardens."),
}


def load_existing_cards(packs_dir):
    """Scientific name -> card, from the plant decks build_nature.py wrote, plus hand-made extras."""
    cards = {}
    for deck_id in SOURCE_DECKS:
        with open(os.path.join(packs_dir, deck_id + ".json"), encoding="utf-8") as f:
            for card in json.load(f)["cards"]:
                cards[card["subtitle"]] = card
    # Hand-made cards fill gaps only; a card from the plant decks always wins.
    with open(EXTRA_CARDS, encoding="utf-8") as f:
        for card in json.load(f)["cards"]:
            cards.setdefault(card["subtitle"], card)
    return cards


def guides_line(codes):
    names = [SHORT_NAMES[c] for c in codes]
    listed = ", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else names[0]
    return f"Recommended for home gardens in {len(codes)} of {len(GUIDES)} council planting guides: {listed}."


def build(packs_dir):
    existing = load_existing_cards(packs_dir)
    decks = {key: [] for key in DECKS}
    missing = []

    with open(PICKS, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            source = existing.get(row["repo_name"] or row["scientific_name"])
            if not source:
                missing.append(f'{row["common_name"]} ({row["scientific_name"]})')
                continue
            card = dict(source)  # copy, so the original deck is untouched
            card["id"] = source["id"].replace("mel-plant-", "mel-garden-")
            card["name"] = row["common_name"]
            card["subtitle"] = row["scientific_name"]
            card["badge"] = row["badge"]
            card["description"] = (source.get("description", "") + " " + guides_line(row["guides"].split())).strip()
            decks[row["deck"]].append(card)

    index = []
    for key, (deck_id, title, icon, color, desc) in DECKS.items():
        deck = {
            "id": deck_id, "title": title, "category": "Nature & Wildlife", "icon": icon, "color": color,
            "description": desc, "region": "Greater Melbourne, Australia",
            "attribution": "Plant picks: Melbourne council indigenous planting guides (see tools/build_garden.py). "
                           "Photos: iNaturalist and Flickr contributors (CC0, CC BY, CC BY-SA). "
                           "Text: Wikipedia contributors (CC BY-SA 4.0).",
            "cards": decks[key],
        }
        with open(os.path.join(packs_dir, deck_id + ".json"), "w", encoding="utf-8") as f:
            json.dump(deck, f, ensure_ascii=False, indent=1)
        index.append(deck_id)
        print(f"{title}: {len(decks[key])} cards")

    if missing:
        print(f"\nNo card yet for {len(missing)} picked plants (left out):")
        for name in missing:
            print("  ", name)
    return index


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "..", "data", "packs"))
    build(ap.parse_args().out)
