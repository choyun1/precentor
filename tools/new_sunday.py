#!/usr/bin/env python3
"""Start a Sunday file from the lectionary.

    python tools/new_sunday.py 2026-11-08            # writes parish/sundays/2026-11-08.txt
    python tools/new_sunday.py 2026-11-08 --track 1  # the semicontinuous psalm in the season after Pentecost
    python tools/new_sunday.py 2026-11-08 --show     # print it instead of writing the file

The file comes pre-filled with the day, the appointed psalm and verses, the alternatives, and chants
whose moods match the text, best first, leaving out chants used in the last few months. Pick one,
edit anything you like, then run tools/build.py on it.
"""
import argparse, csv, datetime as dt, os, re, sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import build, lectionary, paths, service   # noqa: E402

DEFAULT_TRACK = int(lectionary.PARISH.get('track', '2'))     # set in parish.txt
RECENT_WEEKS = 12


def read_csv(path):
    return list(csv.DictReader(open(path, encoding='utf-8'))) if os.path.exists(path) else []


def tags(text):
    return [tag.strip() for tag in re.split(r'[;,]', text or '') if tag.strip()]


def groups():
    families = {}
    for line in paths.read(os.path.join(ROOT, 'moods.txt')).splitlines():
        line = line.split('#', 1)[0]
        if ':' in line:
            name, tag_list = line.split(':', 1)
            for tag in tag_list.split(','):
                if tag.strip():
                    families[tag.strip()] = name.strip()
    return families


def score(text_tags, chant_tags, families):
    points, hits = 0.0, []
    for i, tag in enumerate(text_tags):
        weight = 1.0 if i == 0 else 0.75
        if tag in chant_tags:
            points += weight
            hits.append(tag)
        elif any(families.get(chant_tag) and families.get(chant_tag) == families.get(tag) for chant_tag in chant_tags):
            points += 0.4 * weight
    return (points / len(text_tags) if text_tags else 0), hits


def history():
    rows = read_csv(paths.LEGACY_HISTORY)
    for path in sorted(os.listdir(paths.SUNDAYS)) if os.path.isdir(paths.SUNDAYS) else []:
        if path.endswith('.txt') and not path.startswith('_'):
            try:
                sunday = build.parse_sunday(os.path.join(paths.SUNDAYS, path))
                for item in sunday['items']:
                    for name, _ in item['chants']:
                        if name in ('???', '?'):
                            continue
                        rows.append({'date': sunday['date'], 'chant': name, 'text': item['spec']})
            except SystemExit:
                pass
    for row in rows:                    # 'Turle-2 down 2', and 'Turle-5' (a copy of it), are Turle-2
        if row.get('chant') and not row['chant'].startswith('tone:'):
            row['chant'] = paths.split_chant(row['chant'])[0]
    return rows


def text_moods(text_ids, verses):
    """Mood tags of the sections of these texts that overlap the verses being sung."""
    out = []
    for row in read_csv(os.path.join(ROOT, 'texts', 'moods.csv')):
        if row['text'] not in text_ids:
            continue
        if row['verses'] != 'all' and verses is not None:
            first, _, last = row['verses'].partition('-')
            rng = range(int(first), int(last or first) + 1)
            if not any(verse in rng for verse in verses):
                continue
        for tag in tags(row['mood']):
            if tag not in out:
                out.append(tag)
    return out


def suggest(spec, date, n=8):
    segs = build.resolve(spec)
    ids = [os.path.basename(path)[:-4] for path, _ in segs]
    verses = None if any(verse_list is None for _, verse_list in segs) else [verse for _, verse_list in segs for verse in verse_list]
    mood = text_moods(ids, verses)
    families = groups()
    hist = history()
    recent = {entry['chant'] for entry in hist
              if entry['date'][:10] >= (date - dt.timedelta(weeks=RECENT_WEEKS)).isoformat() and entry['date'][:10] < date.isoformat()}
    last = {}
    for entry in hist:
        last[entry['chant']] = max(last.get(entry['chant'], ''), entry['date'][:10])
    out = []
    for chant in paths.catalog():
        points, hits = score(mood, tags(chant.get('Mood')), families)
        if points > 0 and chant['Chant'] not in recent:
            rating = int(chant['Rating']) if (chant.get('Rating') or '').isdigit() else 0
            out.append((points, rating, last.get(chant['Chant'], ''), chant, hits))
    out.sort(key=lambda x: (-x[0], -x[1], x[2]))
    return mood, out[:n], recent


def service_lines(date, service_name=None):
    """The rest of the service, in its order of service: what the imported record already has for
    the date, the service music carried on from last time, and blanks for the rest."""
    import service
    order = service.order_name(service_name, service.day_label(date))
    _, have = service.planned(date)
    have = dict((key, value) for key, value in have if key not in ('also', 'note'))
    _, prev = service.previous_service_music(date, order)
    out = ['', f'# The rest of the service ({order})']
    pad = lambda key: (key + ':').ljust(max(11, len(key) + 2))
    out.append(pad('organist') + have.get('organist', ''))
    for slot in service.slots(order):
        value = have.get(slot['key']) or (prev.get(slot['key'], '') if slot['kind'] == 'service' else '')
        if value or not slot['optional']:
            out.append(pad(slot['key']) + value)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('date')
    parser.add_argument('--track', type=int, choices=(1, 2), default=DEFAULT_TRACK)
    parser.add_argument('--show', action='store_true')
    parser.add_argument('--force', action='store_true', help='overwrite an existing file')
    args = parser.parse_args()
    day = dt.date.fromisoformat(args.date)
    appointed = lectionary.appointed(day)
    if not appointed['psalm']:
        raise SystemExit(f"{day}: {appointed['label']} (Year {appointed['year']}): no psalm in reference/rcl_psalms.csv; write the file by hand")
    psalm, alts = appointed['psalm'], list(appointed['alt'])
    if appointed['key'] and appointed['key'].startswith('proper') and alts and args.track == 2:
        psalm, alts = alts[0], [appointed['psalm']] + alts[1:]
    spec = psalm.replace('Psalm ', '').replace('Ps. ', '')
    lines = [f"# {appointed['label']}, Year {appointed['year']}" + (f" (Track {args.track})" if appointed['key'] and appointed['key'].startswith('proper') else ''),
             f"date:    {day.isoformat()}"]
    if appointed['key'] in ('ash_wednesday', 'good_friday', 'maundy_thursday', 'easter_vigil'):
        name = service.order_name(None, appointed['label'])                    # its order of service, by name
        lines.append(f"service: {name if name != next(iter(service.ORDERS)) else appointed['label']}")
    skipped = []
    cands = [spec] + [x for x in alts]
    chosen = None
    for candidate in cands:
        candidate = candidate.replace('Ps. ', '').strip()
        try:
            build.resolve(candidate)
            chosen = candidate
            break
        except SystemExit as error:
            skipped.append((candidate, str(error)))
    if chosen is None:
        mood, sugg, recent = [], [], set()
        lines.append(f'psalm:   {spec}        # no text for any of the appointed psalms yet')
    else:
        mood, sugg, recent = suggest(chosen, day)
        note = ''
        if re.search(r'\d[a-d]\b', chosen):
            note = '        # a/b/c = part of a verse only; the whole verse is printed'
        lines.append(f'psalm:   {chosen}{note}')
        for candidate, why in skipped:
            lines.append(f'#   (appointed first: {candidate}, which is not in the library yet)')
    alts = [x for x in cands if x.replace('Ps. ', '').strip() != chosen]
    if alts:
        lines.append('#   or:  ' + '   or  '.join(alts))
    lines.append('chant:   ???                       # pick one; ideas below')
    lines += service_lines(day.isoformat(), next((line.split(':', 1)[1].strip() for line in lines if line.startswith('service:')), None))
    lines.append('')
    if sugg:
        lines.append(f"# Chants whose moods match ({', '.join(mood)}), leaving out ones used in the last {RECENT_WEEKS} weeks:")
        for points, rating, last, candidate, hits in sugg:
            lines.append(f"#   {candidate['Chant']:<16} {candidate['Key']} {candidate['Mode'].lower():<6} {candidate['Single/Double'].lower():<7} "
                         f"{'★' * rating:<5} shares: {', '.join(hits) or 'same family'}   last used: {last or 'never'}")
    else:
        lines.append(f"# Text moods: {', '.join(mood) or 'none'}. No chant matches yet: give chants mood tags in the browser.")
    text = '\n'.join(lines) + '\n'
    if args.show:
        print(text)
        return
    os.makedirs(paths.SUNDAYS, exist_ok=True)
    out = os.path.join(paths.SUNDAYS, day.isoformat() + '.txt')
    if os.path.exists(out) and not args.force:
        raise SystemExit(f'{os.path.relpath(out)} already exists (use --force to replace it)')
    open(out, 'w', encoding='utf-8').write(text)
    print(text)
    print('wrote ' + os.path.relpath(out))


if __name__ == '__main__':
    main()
