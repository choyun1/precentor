#!/usr/bin/env python3
"""Find the page for each Sunday and feast on lectionary.episcopalchurch.org, for links to it.

    python tools/lectionary_links.py            # read the site's month pages, update the table
    python tools/lectionary_links.py 2025 2028  # the months from Advent 2025 to the end of 2028

The site gives each day's page a number (lectionary-post/89 is Proper 21, Year A), which can only be
found on its month pages (lectionary.episcopalchurch.org/2026/9). This reads them, matches each Sunday
and feast to the day Precentor's lectionary has for that date, and keeps the numbers in
reference/lectionary_links.csv, saving after each month (so stopping it keeps what it found). One
three-year cycle is enough, since the same page serves the same day every third year. The site keeps
no months before December 2025, so by default this reads from Advent last year to the end of the
year after next, which covers Years A, B, and C. A day still missing links to its month's calendar
instead. Run it again if the site changes.
"""
import csv, datetime as dt, html, os, re, sys, time, urllib.request

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import lectionary   # noqa: E402

OUT = os.path.join(ROOT, 'reference', 'lectionary_links.csv')
ANCHOR = re.compile(r'<a\b[^>]*href="[^"]*lectionary-post/(\d+)\?date=(\d{4}-\d{2}-\d{2})(?:&amp;|&)year=([^"]*)"[^>]*>(.*?)</a>',
                    re.S | re.I)
STOP = {'the', 'of', 'a', 'b', 'c', 'day', 'and', 'in', 'our', 'lord', 'saint'}


def month_page(year, month):
    req = urllib.request.Request(f'{lectionary.SITE}/{year}/{month}', headers={'User-Agent': 'precentor (lectionary links)'})
    with urllib.request.urlopen(req, timeout=60) as response:
        return response.read().decode('utf-8', 'replace')


def anchors(page):
    """-> [(post, date, year, title)]"""
    out = []
    for post, date, year, text in ANCHOR.findall(page):
        title = html.unescape(re.sub(r'<[^>]+>', ' ', text))
        out.append((post, date, html.unescape(year).replace('%20', ' ').replace('%2F', '/'), ' '.join(title.split())))
    return out


def words(text):
    return {word for word in re.findall(r'[a-z]+', text.lower()) if word not in STOP}


def best(cands, label, day):
    """The link for the appointed day among a date's links (a saint may share the date)."""
    def score(candidate):
        post, date, year, title = candidate
        points = 10 * len(words(label) & words(title))       # the day's own name first (All Saints on a Sunday)
        if day.weekday() == 6 and 'sunday' in title.lower():
            points += 2
        if '/' in year:                       # Sundays and the principal feasts carry the office year too
            points += 1
        return points
    return max(cands, key=score)


def main():
    start = [int(x) for x in sys.argv[1:3]]
    today = dt.date.today()
    first = start[0] if start else today.year - 1
    last = start[1] if len(start) > 1 else today.year + 2
    rows = lectionary.table()
    found = {}
    if os.path.exists(OUT):
        for row in csv.DictReader(open(OUT, encoding='utf-8')):
            found[(row['key'], row['year'])] = (row['post'], row['title'])
    months = [(first, 11), (first, 12)] + [(y, month) for y in range(first + 1, last + 1) for month in range(1, 13)]
    new = 0

    def save():
        with open(OUT, 'w', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            writer.writerow(['key', 'year', 'post', 'title'])
            for (key, year), (post, title) in sorted(found.items(), key=lambda x: (x[0][1], x[0][0])):
                writer.writerow([key, year, post, title])
    try:
        for y, month in months:
            new += read_month(y, month, rows, found)
            save()
            time.sleep(0.5)
    except KeyboardInterrupt:
        print('stopped: what was found so far is saved')
    keys = {(key, year) for (key, year) in rows}
    print(f'{len(found)} days linked ({new} new or changed); {len(keys - set(found))} of the psalm table\'s days not yet seen')
    import subprocess                               # Precentor's links are made when it's built
    print('rebuilding Precentor…')
    subprocess.run([sys.executable, os.path.join(TOOLS, 'browser.py')], cwd=ROOT)


def read_month(year, month, rows, found):
    """Add one month's Sundays and feasts to found; returns how many were new or changed."""
    new = 0
    try:
        page = month_page(year, month)
    except Exception as error:
        print(f'{year}-{month:02d}: could not read ({error})')
        return 0
    by_date = {}
    for anchor in anchors(page):
        by_date.setdefault(anchor[1], []).append(anchor)
    for date, cands in by_date.items():
        day = dt.date.fromisoformat(date)
        appointed = lectionary.appointed(day, rows)
        if not appointed['key']:
            continue
        post, _, _, title = best(cands, appointed['label'], day)
        key = (appointed['key'], appointed['year'])
        if found.get(key, (None,))[0] != post:
            new += 1
        found[key] = (post, title)
    print(f'{year}-{month:02d}: {len(by_date)} days')
    return new


if __name__ == '__main__':
    main()
