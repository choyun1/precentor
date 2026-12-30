#!/usr/bin/env python3
"""The rest of the service (hymns, anthems, organ music, service music) and the record of it.

    python tools/service.py hymn 390                                 # look up a hymn: 390. Praise to the Lord…
    python tools/service.py orders                                   # list the orders of service
    python tools/service.py record                                   # every service so far -> schedule/record.csv

Which music a service has is set by its order of service in services.txt (or parish/services.txt):
Eucharist, Evensong, Palm Sunday, Good Friday… each with its own list. A Sunday file then carries the
music under those names as well as the psalm:

    service:    Evensong               # picks the order; without it, the order named like the day, else the first
    organist:   AYC
    prelude:    Prelude in A minor, BWV 543/1 - J. S. Bach (1685-1750)
    opening:    25                     # a hymn number: The Hymnal 1982 unless another book is named
    preces:     Preces & Responses - Anthony Piccolo (b. 1946)
    canticles:  Magnificat & Nunc dimittis - Jessica French (b. 1984)
    anthem:     Song for Athene - John Tavener (1944-2013)
    closing:    36
    postlude:   Fugue in A minor, BWV 543/2 - J. S. Bach (1685-1750)
    also:       Te Deum: Collegium Regale - Herbert Howells (1892-1983)    # anything else, listed where it stands
    note:       Anything else worth writing down about this service.

An anthem's words are kept in parish/anthems/ (one file per anthem; the planner writes them), so they're
typed once and turn up again whenever the anthem is sung.
"""
import csv, datetime as dt, os, re, sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import paths   # noqa: E402

# ------------------------------------------------------------------ orders of service
KINDS = ('hymn', 'anthem', 'service', 'music', 'lesson')
# the names an imported record (schedule.csv) gives pieces, for keys that share their name
DEFAULT_COLUMN = {'prelude': 'Prelude', 'opening': 'Opening', 'gloria in excelsis': 'Gloria', 'gradual': 'Gradual',
                  'offertory': 'Offertory', 'sanctus': 'Sanctus & Benedictus', 'agnus dei': 'Agnus dei',
                  'communion': 'Communion', 'closing': 'Closing', 'postlude': 'Postlude'}
ALIASES = {'gloria-in-excelsis': 'gloria in excelsis', 'lamb of god': 'agnus dei', 'agnus': 'agnus dei',
           'sanctus & benedictus': 'sanctus', 'opening hymn': 'opening', 'closing hymn': 'closing',
           'gradual hymn': 'gradual', 'offertory hymn': 'offertory', 'offertory anthem': 'offertory',
           'communion anthem': 'communion', 'communion hymn': 'communion'}


def services_file():
    own = os.path.join(paths.HOME, 'services.txt')
    return own if paths.PARISH and os.path.exists(own) else os.path.join(ROOT, 'services.txt')


META = {}            # order name -> the settings plugins add (plugins.py), e.g. "spreadsheet: no"


import plugins   # noqa: E402
ORDER_SETTINGS = plugins.order_settings()


def load_orders(path=None):
    """services.txt -> {order name: [slot, ...]}, each slot {key, label, kind, optional, bare, words, columns}."""
    orders, cur = {}, None
    META.clear()
    path = path or services_file()
    if not os.path.exists(path):
        return {'Eucharist': [{'key': slot_key, 'label': slot_key.title(), 'kind': 'music', 'optional': False, 'columns': [column]}
                              for slot_key, column in DEFAULT_COLUMN.items()]}
    for n, raw in enumerate(open(path, encoding='utf-8'), 1):
        line = raw.split('#', 1)[0].rstrip()
        if not line.strip():
            continue
        if not raw[0].isspace():
            cur = line.strip()
            orders[cur] = []
            META[cur] = {}
            continue
        if cur is None or ':' not in line:
            raise SystemExit(f'{path}, line {n}: expected "key: Label (kind)" under a service name')
        key, _, rest = line.strip().partition(':')
        if key.strip().lower() in ORDER_SETTINGS:              # a setting a plugin adds (plugins.py)
            META[cur][key.strip().lower()] = rest.strip()
            continue
        cols = []
        match = re.search(r'\[([^\]]*)\]\s*$', rest)
        if match:
            cols = [column.strip() for column in match.group(1).split(',') if column.strip()]
            rest = rest[:match.start()]
        kind, optional, bare, text, repeat = 'music', False, False, '', False
        match = re.search(r'\(([^)]*)\)\s*$', rest)
        if match:
            words = [word.strip().lower() for word in match.group(1).split(',')]
            if all(word in KINDS + ('optional', 'bare', 'repeat') or word.startswith('words=') for word in words):
                optional, bare, repeat = 'optional' in words, 'bare' in words, 'repeat' in words
                kind = next((word for word in words if word in KINDS), 'music')
                text = next((word[6:].strip() for word in words if word.startswith('words=')), '')
                rest = rest[:match.start()]
        key = key.strip().lower()
        orders[cur].append({'key': key, 'label': rest.strip() or key.title(), 'kind': kind, 'optional': optional,
                            'bare': bare, 'words': text, 'repeat': repeat,
                            'columns': cols or ([DEFAULT_COLUMN[key]] if key in DEFAULT_COLUMN else [])})
    return orders


ORDERS = load_orders()
NOT_MUSIC = {'organist', 'note'} | plugins.sunday_keys()      # lines of a Sunday file that aren't pieces of music
KEYS = {slot['key'] for order in ORDERS.values() for slot in order} | set(ALIASES) | {'also'} | NOT_MUSIC


def order_name(service=None, label=None):
    """The order for a service: named by the service: line, else like the day, else the first."""
    names = list(ORDERS)
    for want in (service, label):
        if not want:
            continue
        for n in names:
            if n.lower() == want.lower():
                return n
        for n in names:                                   # "Christmas Eve (midnight)", "Evensong for All Saints"
            if n.lower() in want.lower() and n != names[0]:
                return n
        words = set(re.findall(r'[a-z]+', want.lower()))
        for n in names[1:]:                               # "Easter Vigil" for "The Great Vigil of Easter"
            if set(re.findall(r'[a-z]+', n.lower())) <= words:
                return n
    return names[0]


def day_label(date):
    try:
        import lectionary
        return lectionary.appointed(dt.date.fromisoformat(date[:10]))['label']
    except Exception:
        return ''


def order_of(sunday):
    svc = sunday.get('service') or ''
    return order_name(svc if svc != 'Eucharist' else None, day_label(sunday['date']))


def slots(order):
    return ORDERS.get(order) or ORDERS[next(iter(ORDERS))]


def slot(order, key):
    return next((entry for entry in slots(order) if entry['key'] == key), None)


# ------------------------------------------------------------------ hymnals
BOOKS = {'EH1982': 'EH1982', 'H82': 'EH1982', 'EH': 'EH1982', 'HYMNAL1982': 'EH1982',
         'LEVAS': 'LEVAS', 'LEVAS2': 'LEVAS', 'LEVASII': 'LEVAS', 'WLP': 'WLP', 'EH1940': 'EH1940', 'EH1928': 'EH1928'}
_hymnals = None


def hymnals():
    global _hymnals
    if _hymnals is None:
        _hymnals = {}
        # hymnal indexes, <BOOK>.csv with columns number,title: in reference/hymnals/ or the parish's hymnals/
        for folder in (os.path.join(ROOT, 'reference', 'hymnals'), os.path.join(paths.HOME, 'hymnals')):
            if not os.path.isdir(folder):
                continue
            for name in sorted(os.listdir(folder)):
                if name.endswith('.csv'):
                    _hymnals.setdefault(name[:-4], {}).update({title_row['number'].strip(): title_row['title'].strip()
                                        for title_row in csv.DictReader(open(os.path.join(folder, name), encoding='utf-8'))})
        # your own wording wins: hymn_titles.csv (book,number,title) in the parish folder
        own = os.path.join(paths.HOME, 'hymn_titles.csv')
        if os.path.exists(own):
            for row in csv.DictReader(open(own, encoding='utf-8')):
                book = BOOKS.get(row['book'].strip().upper(), row['book'].strip())
                _hymnals.setdefault(book, {})[row['number'].strip()] = row['title'].strip()
    return _hymnals


HYMN_RE = re.compile(r'^(?:(?P<b1>(?!S\s?\d)[A-Za-z][A-Za-z0-9]*)\s+)?(?P<n>S\s?\d{1,3}|\d{1,3}[a-z]?)\.?'
                     r'(?:\s*\((?P<b2>[A-Za-z][A-Za-z0-9]*)\))?(?:\s+(?P<t>.+))?$')


def hymn(value):
    """'390' / 'LEVAS 114' / '114 (LEVAS2)' / '390 Praise to the Lord' / 'S278' -> dict, or None if not a hymn."""
    match = HYMN_RE.match((value or '').strip())
    if not match or (match.group('t') and ' - ' in match.group('t')):       # "1. Larghetto … - Handel" is a piece
        return None
    book_code = (match.group('b1') or match.group('b2') or 'EH1982').upper()
    if book_code not in BOOKS:
        return None
    book, num = BOOKS[book_code], match.group('n').replace(' ', '')
    title = (match.group('t') or '').strip() or hymnals().get(book, {}).get(num, '')
    return {'book': book, 'number': num, 'title': title, 'service': num.startswith('S')}


def hymn_text(hymn, show_book=True):
    if hymn['service']:
        return hymn['number'] + (f" ({hymn['title']})" if hymn['title'] and not show_book else '')
    text = hymn['number'] + ('. ' + hymn['title'] if hymn['title'] else '')
    return text + (f" ({hymn['book']})" if show_book else '')


# ------------------------------------------------------------------ anthems
def anthem_dir():
    return os.path.join(paths.HOME, 'anthems')


def slug(text):
    import unicodedata
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode()
    text = re.sub(r"[’']", '', text.lower())
    return re.sub(r'[^a-z0-9]+', '-', text).strip('-')[:60] or 'anthem'


def split_piece(value):
    """'Title - Composer (dates)' -> (title, composer)"""
    title, sep, composer = (value or '').rpartition(' - ')
    return (title.strip(), composer.strip()) if sep else (value.strip(), '')


def read_anthem(path):
    head, _, body = paths.read(path).partition('\n\n')
    anthem = {'file': os.path.basename(path)[:-4], 'title': '', 'composer': '', 'source': '', 'text': body.strip('\n')}
    for line in head.splitlines():
        key, _, value = line.partition(':')
        key = key.strip().lower()
        if key in ('title', 'composer'):
            anthem[key] = value.strip()
        elif key in ('text', 'source', 'words'):
            anthem['source'] = value.strip()
    return anthem


def anthems():
    folder = anthem_dir()
    return [read_anthem(os.path.join(folder, name)) for name in sorted(os.listdir(folder)) if name.endswith('.txt')] if os.path.isdir(folder) else []


def _surname(composer):
    name = re.sub(r'\(.*?\)', '', composer).strip()
    return name.split()[-1].lower() if name else ''


def find_anthem(value, library=None):
    title, composer = split_piece(value)
    norm = lambda text: re.sub(r'[^a-z0-9]', '', text.lower())
    hits = [anthem for anthem in (library if library is not None else anthems()) if norm(anthem['title']) == norm(title)
            and (anthem['composer'] or not composer)]          # fixed words (the Magnificat) only when asked for
    if composer:                                          # Byrd's Ave verum is not Mozart's
        hits = [anthem for anthem in hits if _surname(anthem['composer']) == _surname(composer)]
    return hits[0] if hits else None


def write_anthem(title, composer, source, text):
    os.makedirs(anthem_dir(), exist_ok=True)
    old = find_anthem(f'{title} - {composer}' if composer else title)
    if old and _surname(old['composer']) != _surname(composer):     # never write over another composer's
        old = None
    name = old['file'] if old else slug(title + ('-' + _surname(composer) if composer else ''))
    path = os.path.join(anthem_dir(), name + '.txt')
    head = [f'title:    {title}', f'composer: {composer}']
    if source:
        head.append(f'text:     {source}')
    open(path, 'w', encoding='utf-8').write('\n'.join(head) + '\n\n' + text.strip('\n') + '\n')
    return path



def hymns(value):
    """A hymn number, or several separated by commas or semicolons -> list of hymns; [] if not hymns."""
    text = (value or '').strip()
    if not text:
        return []
    parts = [part.strip() for part in re.split(r'\s*[;,]\s*', text) if part.strip()]
    if len(parts) > 1:
        found = [hymn(part) for part in parts]
        if all(found):
            return found
    single = hymn(text)
    return [single] if single else []


def hymns_text(hymn_list):
    return '; '.join(hymn_text(hymn) for hymn in hymn_list)


def plain_hymns(hymn_list):
    return ', '.join(hymn['number'] if hymn['service'] or hymn['book'] == 'EH1982' else f"{hymn['book']} {hymn['number']}" for hymn in hymn_list)


# ------------------------------------------------------------------ the music of each service
def not_applicable(value):
    """N/A in a field: nothing goes in that place this Sunday (a parish's music schedule writes it so)."""
    return re.sub(r'[\s.]', '', str(value or '')).lower() in ('n/a', 'na')


def all_not_applicable(rows):
    """Every row of one date in the imported record is N/A: a Sunday without music."""
    return bool(rows) and all(not_applicable(row['item']) for row in rows)


def music(sunday):
    """The (key, value) service lines of a parsed Sunday, keys normalized, empty ones dropped. A Sunday with no
    music (no music: yes) has none, whatever lines its file still holds."""
    if sunday.get('no_music'):
        return []
    return [(ALIASES.get(key, key), value) for key, value in sunday.get('music', []) if value.strip()]


def sunday_files():
    if not os.path.isdir(paths.SUNDAYS):
        return []
    return sorted(os.path.join(paths.SUNDAYS, name) for name in os.listdir(paths.SUNDAYS)
                  if name.endswith('.txt') and not name.startswith('_'))


def schedule():
    path = os.path.join(paths.HOME, 'schedule', 'schedule.csv')
    return list(csv.DictReader(open(path, encoding='utf-8'))) if os.path.exists(path) else []


LABELED = re.compile(r"^([A-Z][\w' &]+?):\s+(.+)$")


def outside_brackets(item):
    """'A - Bach (1685-1750); Communion anthem: B (192; EH1982)' -> its two pieces: split at each '; ' that isn't
    inside brackets."""
    parts, depth, cur = [], 0, ''
    for i, char in enumerate(item):
        depth += (char in '([') - (char in ')]')
        if char == ';' and depth <= 0 and item[i + 1:i + 2].isspace():
            parts.append(cur)
            cur, depth = '', 0
            continue
        cur += char
    return [part.strip() for part in parts + [cur]]


def legacy_items(order, rows):
    """One date of the imported record (schedule.csv) -> (key, value) lines of the given order of service."""
    order_slots = slots(order)
    first_word = lambda text: text.lower().split()[0] if text.split() else ''
    got, extra = {}, []
    for row in rows:
        col, item = row['slot'], row['item'].strip()
        if not item or not_applicable(item) or col == 'Psalm':
            continue
        segs = []
        for part in outside_brackets(item):
            segs += re.split(r",\s+(?=[A-Z][\w' ]*hymns?:\s)", part)
        cands = [order_slot for order_slot in order_slots if col in order_slot['columns']]
        loose = []
        for seg in segs:
            seg = seg.strip()
            match = LABELED.match(seg)
            target, value = None, seg
            if match:
                lab = match.group(1).lower()
                target = next((order_slot for order_slot in order_slots if order_slot['label'].lower() == lab), None) or \
                    next((order_slot for order_slot in order_slots if lab.split()[0] == first_word(order_slot['label'])
                          and not (re.search(r'hymns?$', lab) and not re.search(r'hymns?$', order_slot['label'].lower()))), None)
                value = match.group(2)
                if target and target['key'] in got:
                    target = None
                if not target:
                    if hymns(value):
                        extra.append(f"{match.group(1)}: {plain_hymns(hymns(value))}")
                    else:
                        loose.append(seg)
                    continue
            else:
                for slot in order_slots:                                      # "Kyrie S86 (EH1982)"
                    first = slot['label'].split()[0]
                    if seg.lower().startswith(first.lower() + ' ') and hymns(seg[len(first):]):
                        target, value = slot, seg[len(first):].strip()
                        break
            if target:
                got[target['key']] = plain_hymns(hymns(value)) if target['kind'] != 'music' and hymns(value) else value
            else:
                loose.append(seg)
        if loose:
            value = '; '.join(loose)
            free = [order_slot for order_slot in cands if order_slot['key'] not in got]
            target = next((order_slot for order_slot in free if not order_slot['optional']), free[0] if free else None)
            if target:
                got[target['key']] = plain_hymns(hymns(value)) if target['kind'] != 'music' and hymns(value) else value
            else:
                extra.append(f"{col}: {value}")
    keys = [order_slot['key'] for order_slot in order_slots]
    for key, cell in list(got.items()):
        match = re.match(r'^(?:"?)Magnificat (?:&|and) Nunc dimittis(.*)$', cell)
        if match and 'magnificat' in keys and 'nunc dimittis' in keys and key in ('magnificat', 'nunc dimittis'):
            got['magnificat'], got['nunc dimittis'] = 'Magnificat' + match.group(1), 'Nunc dimittis' + match.group(1)
    out = [(order_slot['key'], got[order_slot['key']]) for order_slot in order_slots if order_slot['key'] in got]
    org = next((organist_row['organist'] for organist_row in rows if organist_row.get('organist') and not not_applicable(organist_row['organist'])), '')
    return ([('organist', org)] if org else []) + out + [('also', extra_item) for extra_item in extra]


_services = None


def all_services(refresh=False):
    """Every service on record, oldest first: the imported record (schedule.csv) for dates without a Sunday file,
    then the Sunday files. Each is {date, name, order, items, source}."""
    global _services
    if _services is not None and not refresh:
        return _services
    import build
    out, covered = [], set()
    for path in sunday_files():
        try:
            sunday = build.parse_sunday(path)
        except SystemExit:
            continue
        items = music(sunday)
        name = os.path.basename(path)[:-4]
        if not sunday['date']:
            continue                                   # a psalm on its own, not a service
        if items or sunday['no_music']:
            covered.add(sunday['date'][:10])
        out.append({'date': sunday['date'][:10], 'name': name, 'order': order_of(sunday), 'items': items, 'source': 'file',
                    'no_music': sunday['no_music'],
                    'psalms': [(item['spec'], [n for n, _ in item['chants'] if n not in ('???', '?')]) for item in sunday['items']]})
    by_date = {}                                            # one service per date and occasion (Advent 4 and Christmas Eve)
    for row in schedule():
        by_date.setdefault((row['date'], row.get('occasion', '')), []).append(row)
    per_day = {}
    for date, _ in by_date:
        per_day[date] = per_day.get(date, 0) + 1
    for (date, occ), rows in by_date.items():
        if date in covered:
            continue
        order = order_name(occ, occ)
        psalms = [(psalm_row['item'], []) for psalm_row in rows if psalm_row['slot'] == 'Psalm' and not not_applicable(psalm_row['item'])]
        name = date if per_day[date] == 1 else f"{date} {occ}".strip()
        out.append({'date': date, 'name': name, 'order': order, 'items': legacy_items(order, rows), 'source': 'schedule',
                    'occasion': occ, 'psalms': psalms, 'no_music': all_not_applicable(rows)})
    _services = sorted(out, key=lambda entry: (entry['date'], entry['name']))
    return _services


def planned(date):
    """What the imported record had planned for a date (to fill in the planner)."""
    entry = next((service_entry for service_entry in all_services() if service_entry['date'] == date and service_entry['source'] == 'schedule'), None)
    return (entry['order'], entry['items']) if entry else (None, [])


def previous_service_music(date, order, name=None):
    """Service music of the most recent earlier service of the same order."""
    keys = [slot['key'] for slot in slots(order) if slot['kind'] == 'service']
    for entry in reversed(all_services()):
        if entry['date'] >= date or entry['name'] == name or entry['order'] != order:
            continue
        music = {key: value for key, value in entry['items'] if key in keys}
        if music:
            return entry['date'], music
    return '', {}


# ------------------------------------------------------------------ lessons (Lessons and Carols)
def lessons():
    """parish/lessons.csv: reading -> the one-line summary printed with it (Lessons and Carols)."""
    path = os.path.join(paths.HOME, 'lessons.csv')
    return list(csv.DictReader(open(path, encoding='utf-8'))) if os.path.exists(path) else []


def lesson_key(ref):
    """'Genesis 3:1–22 or 3:1–15' -> 'genesis 3:1' (book, chapter, and first verse)."""
    match = re.match(r'^\s*((?:\d\s*)?[A-Za-z]+)\s*(\d+)\s*:\s*(\d+)', ref.replace('–', '-'))
    return f'{match.group(1).lower().replace(" ", "")} {match.group(2)}:{match.group(3)}' if match else ref.strip().lower()


def split_lesson(text, lib=None):
    """'Genesis 3:1–22 | summary' -> (reading, summary); the summary from lessons.csv if not given."""
    ref, _, summary = text.partition('|')
    ref, summary = ref.strip(), summary.strip()
    if not summary:
        key = lesson_key(ref)
        summary = next((row['summary'] for row in (lib if lib is not None else lessons()) if lesson_key(row['reading']) == key), '')
    return ref, summary


# ------------------------------------------------------------------ the record
def schedule_rows():
    """Every service, one row per piece: date, service, organist, slot, item."""
    rows = []
    for entry in all_services():
        org = next((item_value for item_key, item_value in entry['items'] if item_key == 'organist'), '')
        base = {'date': entry['date'], 'service': entry.get('occasion') or entry['order'], 'organist': org}
        for spec, chants in entry['psalms']:
            rows.append(dict(base, slot='Psalm', item=spec + (f" ({', '.join(chant.replace('tone:', 'Tone ') for chant in chants)})" if chants else ''), kind='psalm', key='psalm'))
        for key, value in entry['items']:
            if key in NOT_MUSIC:
                continue
            slot_info = slot(entry['order'], key)
            rows.append(dict(base, slot=slot_info['label'].replace(' {hymn|anthem}', '') if slot_info else ('Other' if key == 'also' else key), item=value,
                             kind=slot_info['kind'] if slot_info else 'music', key=key))
    return rows


def placeholder(item):
    """Not a piece: '???', 'TBD', 'N/A', or a word a parish writes in a piece's place (parish.txt "not music:", say
    SNOW DAY for a service that was canceled)."""
    import lectionary
    text = re.sub(r'[\s?.\-–—]', '', str(item or '')).lower()
    words = {re.sub(r'[\s?.\-–—]', '', word).lower() for word in lectionary.PARISH.get('not music', '').split(',')}
    return not text or not_applicable(item) or text in ({'tbd', 'tba'} | words - {''})


def not_music():
    """parish.txt "not music:", for the page."""
    import lectionary
    return [word.strip() for word in lectionary.PARISH.get('not music', '').split(',') if word.strip()]


def family(key, kind):
    return 'anthem' if kind == 'anthem' else 'organ' if key in ('prelude', 'postlude') else key


def repertoire():
    """Everything done before, by family (organ, anthem, preces…): {family: [[item, [dates]], ...]}."""
    out = {}
    for row in schedule_rows():
        if row['kind'] in ('psalm', 'hymn', 'service') or row['key'] == 'also' or hymns(row['item']) or placeholder(row['item']):
            continue
        out.setdefault(family(row['key'], row['kind']), {}).setdefault(row['item'].strip(), set()).add(row['date'])
    return {slot: sorted(([item, sorted(dates)] for item, dates in items.items()), key=lambda x: x[1][-1], reverse=True)
            for slot, items in out.items()}


def hymn_history():
    """'EH1982 390' -> dates sung."""
    out = {}
    for row in schedule_rows():
        if row['kind'] in ('hymn', 'anthem') or row['key'] == 'also':
            text = row['item'].split(':', 1)[1] if row['key'] == 'also' and ':' in row['item'] else row['item']
            for hymn in hymns(text):
                if not hymn['service']:
                    out.setdefault(f"{hymn['book']} {hymn['number']}", []).append(row['date'])
    return out


def main():
    args = sys.argv[1:]
    if args and args[0] == 'record':
        out = os.path.join(paths.HOME, 'schedule', 'record.csv')
        os.makedirs(os.path.dirname(out), exist_ok=True)
        rows = schedule_rows()
        with open(out, 'w', newline='', encoding='utf-8') as file:
            writer = csv.DictWriter(file, fieldnames=['date', 'service', 'organist', 'slot', 'item'], extrasaction='ignore')
            writer.writeheader()
            writer.writerows(rows)
        print(f'{len(rows)} rows -> {os.path.relpath(out)}')
    elif args and args[0] == 'orders':
        print('from ' + os.path.relpath(services_file()))
        for n, order_slots in ORDERS.items():
            print(f"\n{n}\n" + '\n'.join(f"  {slot['key'] + ':':<20}{slot['label']:<30}{slot['kind']}{', optional' if slot['optional'] else ''}" for slot in order_slots))
    elif len(args) >= 2 and args[0] == 'hymn':
        hymn_list = hymns(' '.join(args[1:]))
        print(hymns_text(hymn_list) if hymn_list else 'not a hymn number')
    else:
        print(__doc__)


if __name__ == '__main__':
    main()
