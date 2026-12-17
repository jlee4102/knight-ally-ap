"""Turn a storage stack list into the week's bid/buy rows.

Hand-building these from screenshots is how a Morion lot and a Frozen
Tear ended up on an auction list: the rules that say what is sellable,
what it costs and how big a lot gets already live in ap_rules.json, so
this reads them instead of remembering them. Anything the book has no
price for is held back and named, never guessed at.

    python make_lots.py stacks.txt            -> bid-<date>.tsv, buy-<date>.tsv

stacks.txt is one stack per line: "4  Golden Gloves Insignia Fragment".
"""
import io, json, re, sys
from datetime import datetime

RULES = json.load(io.open("ap_rules.json", encoding="utf-8"))
NEVER = [n.lower() for n in RULES["not_for_sale_guild_leader_only"]]

# The game's names and the book's names are not the same words. Only
# the cases the book cannot match on its own are spelled out here.
SAME_AS = {
    "crystal of liberation": "Crystal of Liberation (Potential)",
    "higher arcane scroll of": "Higher Arcane Scroll",
    "superior arcane scroll of": "Superior Arcane Scroll",
    "brilliant enhancement scroll selection chest": "Brilliant Enhancement Scroll Selection Chest",
    "pitch-black enhancement scroll selection chest": "Pitch-black Enhancement Scroll Selection Chest",
    "skill book -": "Skill book",
}


def find(item):
    """The book entry for an in-game name, or None if it has no price."""
    plain = re.sub(r"\s*\((bound|unbound)\)\s*$", "", item.strip(), flags=re.I)
    low = plain.lower()
    # Exact names only. Matching "Gold" as a substring held back every
    # Golden Insignia fragment in the guild's storage.
    if low in NEVER:
        return None, plain
    for prefix, book in SAME_AS.items():
        if low.startswith(prefix):
            low = book.lower()
            break
    for entry in RULES["items"]:
        names = [entry["name"]] + entry.get("aliases", [])
        if any(low == n.lower() for n in names):
            return entry, plain
    return None, plain


def listed_as(plain, entry):
    """The name a listing shows: what the item is, then which one.

    A colour is what tells two identical-looking scrolls apart, and for
    the selection chest it is the restriction on what the winner may
    pick. Where there is no colour but the book calls it something
    else, the book name rides along in brackets so the price is
    traceable to the rule that set it.
    """
    colour = RULES["variant_colours"].get(plain)
    if colour:
        return f"{plain} - {colour.upper()}"
    # Only when the book calls it something genuinely different. "Chest II"
    # already contains "Chest", and repeating it back reads as a mistake.
    if entry["name"].lower() not in plain.lower():
        return f"{plain} [{entry['name']}]"
    return plain


def lots(qty, entry):
    """One stack as the lot sizes the book allows."""
    cap = entry.get("max_qty") or qty
    return [cap] * (qty // cap) + ([qty % cap] if qty % cap else [])


stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
bid, buy, held = [], [], []
for line in io.open(sys.argv[1], encoding="utf-8"):
    line = line.strip()
    if not line or line.startswith("#"):
        continue
    count, _, name = line.partition("\t") if "\t" in line else line.partition(" ")
    entry, plain = find(name)
    if entry is None:
        held.append(f"{count.strip():>6}  {plain}")
        continue
    for size in lots(int(count), entry):
        unit = entry.get("min_bid") or entry.get("price")
        row = (f"{stamp}\t{listed_as(plain, entry)} \u00d7{size}\t{size}\t"
               f"{entry['method']}\t{unit}\t{unit * size}\tAvailable")
        (bid if entry["method"] == "auction" else buy).append(row)

today = datetime.now().strftime("%m%d")
for rows, kind in ((bid, "bid"), (buy, "buy")):
    io.open(f"{kind}-{today}.tsv", "w", encoding="utf-8").write(
        "\n".join(rows) + "\n")
    print(f"{kind}-{today}.tsv: {len(rows)} lots")
print("\nheld back (no price in the book, or leader's):")
print("\n".join(held) or "  nothing")
