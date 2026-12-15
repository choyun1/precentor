#!/usr/bin/env python3
"""A short plain-text summary of the services planned in the Service planner: date, day, psalm and chant, and
the rest of the music, one line each, with hymn titles spelled out.

    python tools/summary.py                     # the services from today on -> printed
    python tools/summary.py --from 2026-09-01   # from another date
    python tools/summary.py --all               # every service with a Sunday file
    python tools/summary.py -o summary.txt      # written to a file

The planner's "Summary (.txt)" button downloads the same text (/api/summary).
"""
import argparse, datetime as dt, os, re, sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import lectionary, service   # noqa: E402

WIDTH = 18          # the labels' column


def label(order, key, value):
    """A line's label from the order of service: 'Offertory {hymn|anthem}' -> 'Offertory hymn' for a hymn."""
    if key == 'also':
        return 'Also'
    s = service.slot(order, key) or next((x for o in service.ORDERS.values() for x in o if x['key'] == key), None)
    text = s['label'] if s else key.title()
    return re.sub(r'\{hymn\|anthem\}', 'hymn' if service.hymns(value) else 'anthem', text).strip()


def piece(order, key, value):
    """A line's value: hymn numbers with their titles, a piece's parts (|) joined."""
    s = service.slot(order, key)
    if not s or s['kind'] not in ('music', 'lesson'):
        hs = service.hymns(value)
        if hs:
            return '; '.join(service.hymn_text(h, show_book=h['book'] != 'EH1982') for h in hs)
    return ' — '.join(p.strip() for p in value.split('|') if p.strip())


def day_name(date):
    try:
        a = lectionary.appointed(dt.date.fromisoformat(date))
        return f"{a['label']}, Year {a['year']}" if a.get('key') else ''
    except Exception:
        return ''


def nice_date(date):
    d = dt.date.fromisoformat(date)
    return f"{d:%A}, {d:%B} {d.day}, {d.year}"


def line(name, value):
    name += ':'
    return f"  {name:<{WIDTH}}{value}" if len(name) < WIDTH else f"  {name} {value}"


def summary(start=None, everything=False, today=None):
    """The text: every service with a Sunday file from start (default today) on, or all of them."""
    today = today or dt.date.today().isoformat()
    start = None if everything else (start or today)
    hide = service.NOT_MUSIC - {'organist', 'note'}          # a plugin's own lines (the email, the spreadsheet)
    shown = [e for e in service.all_services(refresh=True)
             if e['source'] == 'file' and (start is None or e['date'] >= start)]
    parish = lectionary.PARISH.get('name', '')
    head = (f"{parish}: " if parish else '') + ('every service planned' if start is None
                                                else 'services planned from ' + nice_date(start))
    out = [head, f"(from the Service planner, {nice_date(today)})", '']
    if not shown:
        out.append('Nothing planned yet.')
    for e in shown:
        order, title = e['order'], nice_date(e['date'])
        extra = e['name'][len(e['date']):].strip('-_ ')                # 2026-12-24-midnight -> midnight
        out.append(' · '.join(x for x in (title + (f' ({extra})' if extra else ''), day_name(e['date']), order) if x))
        for spec, chants in e.get('psalms', []):
            what = ('Psalm ' + spec) if spec[:1].isdigit() else spec
            ch = ', '.join(c.replace('tone:', 'Tone ').replace('tone ', 'Tone ') for c in chants)
            out.append(line('Psalm', what + (f' ({ch})' if ch else '')))
        notes = []
        for k, v in e['items']:
            if k in hide:
                continue
            if k == 'note':
                notes.append(v)
            elif k == 'organist':
                out.append(line('Organist', v))
            else:
                out.append(line(label(order, k, v), piece(order, k, v)))
        out += [line('Note', n) for n in notes]
        out.append('')
    return '\n'.join(out).rstrip() + '\n'


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--from', dest='start', help='the first date (YYYY-MM-DD); default today')
    ap.add_argument('--all', action='store_true', help='every service with a Sunday file')
    ap.add_argument('-o', '--out', help='write it to this file')
    a = ap.parse_args()
    text = summary(a.start, a.all)
    if a.out:
        with open(a.out, 'w', encoding='utf-8') as fh:
            fh.write(text)
        print('-> ' + a.out)
    else:
        sys.stdout.write(text)


if __name__ == '__main__':
    main()
