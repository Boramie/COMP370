import csv
import random
import re
import sys
from pathlib import Path
import argparse


data_dir = Path(__file__).resolve().parent

parser = argparse.ArgumentParser()
parser.add_argument("--raw", type=Path, default=data_dir / "posts_raw.csv")
parser.add_argument(
    "--sample",
    type=Path,
    default=data_dir / "obsession_200_sample_replaced.csv",
)
parser.add_argument("--output", type=Path)
args = parser.parse_args()

raw_file = args.raw if args.raw.is_absolute() else data_dir / args.raw
sample_file = args.sample if args.sample.is_absolute() else data_dir / args.sample
output_file = (
    args.output if args.output and args.output.is_absolute()
    else data_dir / args.output if args.output
    else sample_file.with_name(f"{sample_file.stem}_v2.csv")
)
random_seed = 3702027

FILM_FINGERPRINTS = ["one wish willow", "#obsessionmovie", "obsessionmovie"]
FILM_CONTEXT = [
    "curry barker", "inde navarrette", "cooper tomlinson", "michael johnston",
    "megan lawless", "andy richter", "movie", "film", "trailer", "theater",
    "theatre", "cinema", "ticket", "screening", "cast", "director", "review",
    "box office", "horror", "release", "premiere", "sequel", "opening weekend",
    "watched", "watching", "saw it", "seen it", "masterpiece", "favorite",
    "favourite", "scary", "disturbing", "good", "great", "bad", "love", "loved",
    "hate", "overhyped", "recommend", "enjoyed", "worth it",
]


def is_about_obsession_post(text):
    text = re.sub(r"\s+", " ", (text or "").lower()).strip()
    if any(term in text for term in FILM_FINGERPRINTS):
        return True
    has_title = re.search(r"\bobsession\b", text) is not None
    has_context = any(term in text for term in FILM_CONTEXT)
    return has_title and has_context


def is_marked_no(row):
    decision = (row.get("include") or "").strip().lower()
    reason = (row.get("exclusion_reason") or "").strip()
    return decision.startswith(("no", "n", "exclude", "false")) or (
        bool(reason) and not decision.startswith(("yes", "y", "include", "true"))
    )


for path in (raw_file, sample_file):
    if not path.exists():
        sys.exit(f"Could not find {path}")

with raw_file.open("r", newline="", encoding="utf-8-sig") as f:
    raw_reader = csv.DictReader(f)
    raw_rows = list(raw_reader)
    raw_fields = raw_reader.fieldnames or []

with sample_file.open("r", newline="", encoding="utf-8-sig") as f:
    sample_reader = csv.DictReader(f)
    sample_rows = list(sample_reader)
    sample_fields = sample_reader.fieldnames or []

if not sample_rows:
    sys.exit("The sample CSV has no rows.")
if "include" not in sample_fields:
    sys.exit("The sample CSV needs an 'include' column. Mark uncodeable rows No in Excel.")

rejected = [row for row in sample_rows if is_marked_no(row)]
kept = [row for row in sample_rows if not is_marked_no(row)]
if not rejected:
    sys.exit("No rows marked No were found. Mark uncodeable rows No and save the CSV first.")

used_uris = {(row.get("post_uri") or "").strip() for row in sample_rows}
replacement_candidates = []
seen_uris = set(used_uris)

for row in raw_rows:
    if (row.get("movie") or "").strip().casefold() != "obsession":
        continue
    uri = (row.get("post_uri") or "").strip()
    if not uri or uri in seen_uris:
        continue
    if not is_about_obsession_post(row.get("raw_text", "")):
        continue
    seen_uris.add(uri)
    replacement_candidates.append(row)

if len(replacement_candidates) < len(rejected):
    sys.exit(
        f"Need {len(rejected)} replacements, but only "
        f"{len(replacement_candidates)} unused candidates passed the text filter."
    )

replacements = random.Random(random_seed).sample(replacement_candidates, len(rejected))
fields = list(dict.fromkeys(["sample_id"] + sample_fields + raw_fields))
updated_rows = kept + replacements
random.Random(random_seed + 1).shuffle(updated_rows)

with output_file.open("w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    for sample_id, row in enumerate(updated_rows, start=1):
        row = dict(row)
        row["sample_id"] = sample_id
        if row in replacements:
            row["include"] = ""
            row["exclusion_reason"] = ""
        writer.writerow({field: row.get(field, "") for field in fields})

print(f"Rows marked No: {len(rejected)}")
print(f"Replacement posts sampled: {len(replacements)}")
print(f"Rows in updated sample: {len(updated_rows)}")
print(f"Saved: {output_file}")
