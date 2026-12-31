"""Build a local, date-verified reading shelf from public Guardian archives."""

import html
import json
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

SECTIONS = {
    "sport": "sports",
    "football": "sports",
    "film": "entertainment",
    "music": "entertainment",
    "tv_and_radio": "entertainment",
    "world": "current_affairs",
    "business": "current_affairs",
    "technology": "current_affairs",
}
CACHE = Path("cache")


def read(url):
    time.sleep(1)
    return subprocess.check_output(
        [
            "curl",
            "-fsSL",
            "--max-time",
            "30",
            "--retry",
            "2",
            "--retry-delay",
            "12",
            url,
        ]
    ).decode("utf8")


def archive(job):
    day, section = job
    stamp = date.fromisoformat(day).strftime("%Y/%b/%d").lower()
    url = f"https://www.theguardian.com/{section}/{stamp}/all"
    url = url.replace("tv_and_radio", "tv-and-radio")
    try:
        links = re.findall(
            r'href="(https://www.theguardian.com/[^"?]+/' + stamp + r'/[\w-]+)"',
            read(url),
        )
        return [
            (day, SECTIONS[section], link)
            for link in list(
                dict.fromkeys(
                    x
                    for x in links
                    if "/live/" not in x
                    and "/video/" not in x
                    and "/gallery/" not in x
                    and "/audio/" not in x
                )
            )[:3]
        ]
    except (
        subprocess.CalledProcessError,
        ValueError,
        TypeError,
        KeyError,
        IndexError,
    ) as error:
        print(url, error)
        return []


def article(job):
    day, topic, url = job
    try:
        page = read(url)
        data = json.loads(
            re.search(
                r'<script type="application/ld\+json">(.*?)</script>', page, re.DOTALL
            )[1]
        )
        if isinstance(data, list):
            data = data[0]
        if data["datePublished"][:10] != day:
            return
        body = page.split("article-body-commercial-selector", 1)[1].split("</article>")[
            0
        ]
        paragraphs = [
            html.unescape(re.sub("<[^>]+>", "", x)).strip()
            for x in re.findall(r"<p\b[^>]*>(.*?)</p>", body, re.DOTALL)
        ]
        if paragraphs:
            return {
                "title": html.unescape(data["headline"]),
                "url": url,
                "topic": topic,
                "published_date": day,
                "body": "\n".join(paragraphs),
            }
    except (
        subprocess.CalledProcessError,
        ValueError,
        TypeError,
        KeyError,
        IndexError,
    ) as error:
        print(url, str(error)[:70])


def fetch(days):
    CACHE.mkdir(exist_ok=True)
    manifest = json.loads(Path("sources.json").read_bytes())
    with ThreadPoolExecutor(2) as pool:
        for day in days:
            path = CACHE / (day + ".json")
            if path.exists():
                continue
            if day in manifest:
                jobs = [(day, topic, url) for topic, url in manifest[day]]
            else:
                jobs = [
                    job
                    for group in pool.map(archive, [(day, s) for s in SECTIONS])
                    for job in group
                ]
            partial = CACHE / (day + ".partial")
            items = json.loads(partial.read_bytes()) if partial.exists() else {}
            for a in pool.map(article, [job for job in jobs if job[2] not in items]):
                if a:
                    items[a["url"]] = a
                    partial.write_text(json.dumps(items), encoding="utf8")
            items = {url: items[url] for _, _, url in jobs if url in items}
            print(day, len(items), flush=True)
            if len(items) < 10 or (day in manifest and len(items) != len(jobs)):
                raise RuntimeError(
                    f"Incomplete archive for {day}. Retry later to resume."
                )
            if items:
                path.write_text(
                    json.dumps(list(items.values()), indent=2), encoding="utf8"
                )
                partial.unlink(missing_ok=True)


if __name__ == "__main__":
    fetch(sys.argv[1:])
