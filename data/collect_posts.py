import csv
import os
import time
from atproto import Client, models

MOVIES = [
    ("Obsession", '"Obsession" "Curry Barker"', "2026-05-01", "2026-06-15"),
    ("Backrooms", '"Backrooms" "Kane Parsons"', "2026-05-15", "2026-06-29"),
    ("The Odyssey", '"The Odyssey" "Christopher Nolan" film', "2026-07-03", "2026-08-17"),
    ("Spider-Man: Brand New Day", '"Brand New Day" "Spider-Man"', "2026-07-17", "2026-08-31"),
]

OUTPUT_DIR = "data"
POSTS_FILE = os.path.join(OUTPUT_DIR, "posts_raw.csv")
LOG_FILE = os.path.join(OUTPUT_DIR, "query_log.csv")

client = Client()
client.login(
    os.environ["BSKY_HANDLE"],
    os.environ["BSKY_APP_PASSWORD"]
)

rows_by_uri = {}
query_log = []


def save_outputs():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    with open(POSTS_FILE, "w", newline="", encoding="utf-8") as f:
        fields = [
            "movie", "post_uri", "created_at", "author",
            "raw_text", "include", "exclusion_reason"
        ]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows_by_uri.values())

    if query_log:
        with open(LOG_FILE, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=query_log[0].keys())
            writer.writeheader()
            writer.writerows(query_log)


def search_with_retry(params):
    for attempt in range(5):
        try:
            return client.app.bsky.feed.search_posts(params=params)
        except Exception as error:
            transient = any(code in str(error) for code in
                            ("408", "429", "500", "502", "503", "504"))
            if not transient or attempt == 4:
                raise

            delay = 2 ** (attempt + 1)
            print(f"Temporary API error; retrying in {delay} seconds.")
            time.sleep(delay)


for movie, query, since, until in MOVIES:
    print(f"\nSearching {movie}: {query} ({since} to {until})")

    cursor = None
    pages = 0
    hit_total = ""

    log_entry = {
        "movie": movie,
        "query": query,
        "since_utc": since,
        "until_utc_exclusive": until,
        "pages_collected": 0,
        "api_hit_total_if_returned": "",
        "unique_posts_collected": 0,
    }
    query_log.append(log_entry)

    while True:
        params = models.AppBskyFeedSearchPosts.Params(
            q=query,
            lang="en",
            sort="latest",
            since=since,
            until=until,
            limit=25,
            cursor=cursor,
        )

        response = search_with_retry(params)
        pages += 1

        if not hit_total:
            hit_total = getattr(response, "hits_total", "") or ""

        for view in response.posts:
            record = view.record
            rows_by_uri[(movie, view.uri)] = {
                "movie": movie,
                "post_uri": view.uri,
                "created_at": getattr(record, "created_at", ""),
                "author": getattr(view.author, "handle", ""),
                "raw_text": getattr(record, "text", ""),
                "include": "",
                "exclusion_reason": "",
            }

        log_entry["pages_collected"] = pages
        log_entry["api_hit_total_if_returned"] = hit_total
        log_entry["unique_posts_collected"] = sum(
            1 for movie_name, _ in rows_by_uri if movie_name == movie
        )
        save_outputs()

        cursor = getattr(response, "cursor", None)
        if not cursor or not response.posts:
            break

        time.sleep(0.2)

    print(f"Collected {log_entry['unique_posts_collected']} candidates for {movie}.")

print(f"\nSaved {len(rows_by_uri)} candidate rows to {POSTS_FILE}")
