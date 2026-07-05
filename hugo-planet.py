import feedparser
import datetime
import pytz
import heapq
import json
from typing import List, Tuple
import yaml
import html2text

verbose = False

def parse_date(date_string: str) -> datetime.datetime:
    return datetime.datetime.strptime(date_string, "%a, %d %b %Y %H:%M:%S %z")

def parse_legacy_date(date_string: str) -> datetime.datetime:
    return datetime.datetime.strptime(date_string, "%Y-%m-%d %H:%M")

def get_latest_items(feed_urls: List[str], num_items: int, num_blog_items: int, max_weeks: int, skip_item: str) -> List[Tuple[datetime.datetime, str, str, str, str]]:
    all_items = []
    convert = html2text.HTML2Text()
    convert.ignore_links = False
    convert.ignore_images = False
    convert.wrap_list_items = False
    convert.wrap_links = False
    convert.wrpa_tables = False

    for url in feed_urls:
        feed = feedparser.parse(url)
        channel_title = feed.feed.title
        channel_link = feed.feed.link
        now = datetime.datetime.now()
        cutoff = datetime.timedelta(weeks=max_weeks)
        utc = pytz.UTC

        for item in feed.entries[:num_blog_items]:  # Get the last items from each feed
            pub_date = None
            title = None

            try:
                pub_date = parse_date(item.published)
            except:
                pub_date = parse_legacy_date(item.date)

            if pub_date.utcoffset() == None:
                pub_date = utc.localize(pub_date)

            if (pub_date < utc.localize(now) - cutoff):
                continue

            try:
                title = item.title
            except:
                title = item.content[0]['value']

            summary = ""
            try:
                summary = convert.handle(item.content[0].value)
            except:
                summary = convert.handle(item.summary)

            link = item.link

            #Skip items with title "yaml_title"
            if title.strip().lower() == skip_item.strip().lower():
              continue

            # Use a tuple with negative timestamp for reverse sorting
            heapq.heappush(all_items, (-pub_date.timestamp(), pub_date, channel_title, channel_link, title, link, summary))

    # Get the latest num_items
    return [heapq.heappop(all_items) for _ in range(min(num_items, len(all_items)))]

def generate_yaml_front_matter(title: str, author: str, name: str, weight: str, icon: str) -> str:
    current_date = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    yaml_content = f"""---
title: {title}
author: {author}
date: {current_date}
generated: {current_date}
type: page
menu:
    main:
        name: {name}
        weight: {weight}
        params:
            icon: {icon}
---

"""
    return yaml_content

def ord(n):
    return str(n) + (
        "^th^" if 4 <= n % 100 <= 20 else {1: "^st^", 2: "^nd^", 3: "^rd^"}.get(n % 10, "^th^")
    )

def get_author(channel_title, feed_authors):
    return feed_authors[channel_title]

def generate_markdown(items: List[Tuple[datetime.datetime, str, str, str, str]], feed_authors) -> str:
    markdown = ''
    for _, pub_date, channel_title, channel_link, title, link, summary in items:
        markdown += f'# [{title}]({link})\n'
        markdown += f'> Posted by {get_author(channel_title, feed_authors)} in [{channel_title}]({channel_link}) on {pub_date.strftime("%A, %B")} {ord(pub_date.day)}\n\n'
        markdown += f'{summary}\n---\n'
    return markdown

def main():
    # Read configuration from YAML file
    with open("config.yaml", "r") as config_file:
        config = yaml.safe_load(config_file)

    feed_urls = config["feed_urls"]
    feed_authors = config["feed_authors"]
    num_items = config["num_items"]
    num_blog_items = config["num_blog_items"]
    max_weeks = config["max_weeks"]
    output_file = config["output_file"]
    yaml_title = config["yaml_title"]
    yaml_author = config["yaml_author"]
    yaml_menu = config["yaml_menu"]
    yaml_weight = config["yaml_weight"]
    yaml_icon = config["yaml_icon"]

    latest_items = get_latest_items(feed_urls, num_items, num_blog_items, max_weeks, yaml_title)

    yaml_front_matter = generate_yaml_front_matter(yaml_title, yaml_author, yaml_menu, yaml_weight, yaml_icon)
    markdown_content = generate_markdown(latest_items, feed_authors)

    full_content = yaml_front_matter + markdown_content

    with open(output_file, "w") as f:
        f.write(full_content)

    if verbose:
        print(f"Markdown file '{output_file}' has been generated with YAML front matter and the latest {num_items} items.")

if __name__ == "__main__":
    main()
