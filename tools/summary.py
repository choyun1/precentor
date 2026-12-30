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
    slot = service.slot(order, key) or next((x for order_slots in service.ORDERS.values() for x in order_slots if x['key'] == key), None)
    text = slot['label'] if slot else key.title()
    return re.sub(r'\{hymn\|anthem\}', 'hymn' if service.hymns(value) else 'anthem', text).strip()


def piece(order, key, value):
    """A line's value: hymn numbers with their titles, a piece's parts (|) joined."""
    slot = service.slot(order, key)
    if not slot or slot['kind'] not in ('music', 'lesson'):
        hymns = service.hymns(value)
        if hymns:
            return '; '.join(service.hymn_text(hymn, show_book=hymn['book'] != 'EH1982') for hymn in hymns)
    return ' — '.join(part.strip() for part in value.split('|') if part.strip())


def day_name(date):
    try:
        appointed = lectionary.appointed(dt.date.fromisoformat(date))
        return f"{appointed['label']}, Year {appointed['year']}" if appointed.get('key') else ''
    except Exception:
        return ''


def nice_date(date):
    day = dt.date.fromisoformat(date)
    return f"{day:%A}, {day:%B} {day.day}, {day.year}"


def line(name, value):
    name += ':'
    return f"  {name:<{WIDTH}}{value}" if len(name) < WIDTH else f"  {name} {value}"


def summary(start=None, everything=False, today=None):
    """The text: every service with a Sunday file from start (default today) on, or all of them."""
    today = today or dt.date.today().isoformat()
    start = None if everything else (start or today)
    hide = service.NOT_MUSIC - {'organist', 'note'}          # a plugin's own lines (the email, the spreadsheet)
    shown = [entry for entry in service.all_services(refresh=True)
             if entry['source'] == 'file' and (start is None or entry['date'] >= start)]
    parish = lectionary.PARISH.get('name', '')
    head = (f"{parish}: " if parish else '') + ('every service planned' if start is None
                                                else 'services planned from ' + nice_date(start))
    out = [head, f"(from the Service planner, {nice_date(today)})", '']
    if not shown:
        out.append('Nothing planned yet.')
    for entry in shown:
        order, title = entry['order'], nice_date(entry['date'])
        extra = entry['name'][len(entry['date']):].strip('-_ ')                # 2026-12-24-midnight -> midnight
        out.append(' · '.join(x for x in (title + (f' ({extra})' if extra else ''), day_name(entry['date']), order) if x))
        for spec, chants in entry.get('psalms', []):
            what = ('Psalm ' + spec) if spec[:1].isdigit() else spec
            chant_names = ', '.join(chant.replace('tone:', 'Tone ').replace('tone ', 'Tone ') for chant in chants)
            out.append(line('Psalm', what + (f' ({chant_names})' if chant_names else '')))
        notes = []
        for key, value in entry['items']:
            if key in hide:
                continue
            if key == 'note':
                notes.append(value)
            elif key == 'organist':
                out.append(line('Organist', value))
            else:
                out.append(line(label(order, key, value), piece(order, key, value)))
        out += [line('Note', n) for n in notes]
        out.append('')
    return '\n'.join(out).rstrip() + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--from', dest='start', help='the first date (YYYY-MM-DD); default today')
    parser.add_argument('--all', action='store_true', help='every service with a Sunday file')
    parser.add_argument('-o', '--out', help='write it to this file')
    args = parser.parse_args()
    text = summary(args.start, args.all)
    if args.out:
        with open(args.out, 'w', encoding='utf-8') as file:
            file.write(text)
        print('-> ' + args.out)
    else:
        sys.stdout.write(text)


if __name__ == '__main__':
    main()
