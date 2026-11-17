import csv
import random
import sys
from pathlib import Path

# Keep this script in movie_project/data, beside posts_raw.csv.
data_dir = Path(__file__).resolve().parent
input_file = data_dir / "posts_raw.csv"
output_file = data_dir / "obsession_200_sample.csv"

sample_size = 200
random_seed = 3702026  # Reproducible if the source file stays the same.

if not input_file.exists():
    sys.exit(f"Could not find {input_file}. Put this script beside posts_raw.csv.")

with input_file.open("r", newline="", encoding="utf-8-sig") as csv_file:
    reader = csv.DictReader(csv_file)

    if not reader.fieldnames or "movie" not in reader.fieldnames:
        sys.exit("The CSV needs a 'movie' column. Check that you are using posts_raw.csv.")

    fieldnames = reader.fieldnames
    candidates = []
    seen_uris = set()

    for row in reader:
        if (row.get("movie") or "").strip().casefold() != "obsession":
            continue

        # Avoid sampling the same post more than once.
        uri = (row.get("post_uri") or "").strip()
        if uri and uri in seen_uris:
            continue
        if uri:
            seen_uris.add(uri)

        candidates.append(row)

if len(candidates) < sample_size:
    sys.exit(
        f"Found only {len(candidates)} unique Obsession posts; "
        f"need at least {sample_size}."
    )

sample = random.Random(random_seed).sample(candidates, sample_size)

output_fields = ["sample_id"] + [
    name for name in fieldnames if name != "sample_id"
]

with output_file.open("w", newline="", encoding="utf-8-sig") as csv_file:
    writer = csv.DictWriter(csv_file, fieldnames=output_fields)
    writer.writeheader()

    for sample_id, row in enumerate(sample, start=1):
        writer.writerow({"sample_id": sample_id, **row})

print(f"Obsession candidates: {len(candidates)}")
print(f"Sampled posts: {len(sample)}")
print(f"Saved CSV: {output_file}")
