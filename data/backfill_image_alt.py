import argparse
import csv
import os
import sys
import time
from pathlib import Path

from atproto import Client


def extract_image_details(embed):
    """Return image count and any available alt text from an embed tree."""
    alts = []
    image_count = 0
    visited = set()

    def walk(item):
        nonlocal image_count

        if item is None or id(item) in visited:
            return
        visited.add(id(item))

        images = getattr(item, "images", None) or []
        image_count += len(images)

        for image in images:
            alt = (getattr(image, "alt", "") or "").strip()
            if alt:
                alts.append(alt)

        walk(getattr(item, "media", None))

        record = getattr(item, "record", None)
        walk(record)

        for nested in (getattr(record, "embeds", None) or []):
            walk(nested)

    walk(embed)
    return image_count, " | ".join(alts)


def chunks(values, size):
    for start in range(0, len(values), size):
        yield values[start : start + size]


def main():
    parser = argparse.ArgumentParser(
        description="Add Bluesky image alt text to a CSV by fetching its post URIs."
    )
    parser.add_argument("--input", required=True, help="Input CSV with a post_uri column")
    parser.add_argument("--output", required=True, help="New output CSV path")
    args = parser.parse_args()

    input_path = Path(args.input).expanduser().resolve()
    output_path = Path(args.output).expanduser().resolve()

    if not input_path.is_file():
        sys.exit(f"Input CSV not found: {input_path}")
    if input_path == output_path:
        sys.exit("Choose a different --output path so the original CSV is preserved.")

    with input_path.open("r", newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if not reader.fieldnames or "post_uri" not in reader.fieldnames:
            sys.exit("Input CSV must have a 'post_uri' column.")
        fieldnames = list(reader.fieldnames)
        rows = list(reader)

    uris = list(dict.fromkeys(
        (row.get("post_uri") or "").strip() for row in rows
        if (row.get("post_uri") or "").strip()
    ))

    print(f"Rows in CSV: {len(rows)}")
    print(f"Unique post URIs to fetch: {len(uris)}")

    client = Client()
    handle = os.environ.get("BSKY_HANDLE")
    app_password = os.environ.get("BSKY_APP_PASSWORD")
    if handle and app_password:
        client.login(handle, app_password)

    details_by_uri = {}
    for batch_number, batch in enumerate(chunks(uris, 25), start=1):
        try:
            response = client.get_posts(batch)
        except Exception as exc:
            sys.exit(
                f"Could not fetch batch {batch_number} of {((len(uris) + 24) // 25)}: {exc}\n"
                "No output was written. Check your connection/login and rerun."
            )

        for post in (getattr(response, "posts", None) or []):
            if post is None:
                continue
            uri = (getattr(post, "uri", "") or "").strip()
            count, alt_text = extract_image_details(getattr(post, "embed", None))
            details_by_uri[uri] = (count, alt_text)

        print(f"Fetched batch {batch_number}: {len(batch)} posts")
        time.sleep(0.15)

    for column in ("image_count", "image_alt_text"):
        if column not in fieldnames:
            fieldnames.append(column)

    for row in rows:
        uri = (row.get("post_uri") or "").strip()
        count, alt_text = details_by_uri.get(uri, (0, ""))
        row["image_count"] = count
        row["image_alt_text"] = alt_text

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8-sig") as destination:
        writer = csv.DictWriter(destination, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    with_alt = sum(1 for row in rows if (row.get("image_alt_text") or "").strip())
    with_images = sum(1 for row in rows if int(row.get("image_count") or 0) > 0)
    print(f"Rows with image(s): {with_images}")
    print(f"Rows with non-empty image alt text: {with_alt}")
    print(f"Saved enriched CSV: {output_path}")


if __name__ == "__main__":
    main()
