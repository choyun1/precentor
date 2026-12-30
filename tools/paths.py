"""Where things live.

Precentor (this folder) is the general part: tools, style, texts, public-domain chants, lectionary,
tones. Everything belonging to one parish lives in its own folder, `parish/` inside this one
(its own private git repository):

    parish/parish.txt          name, lectionary track, patronal feast, Christmas psalms
    parish/chant_notes.csv     your ratings, mood tags, and notes on every chant
    parish/chants/             chants you may not publish (still under copyright), with catalog.csv
    parish/sundays/            one file per Sunday or service
    parish/output/             the PDFs and images built from them
    parish/site/               Precentor, built for this parish
    parish/legacy/             anything from before (old files, history.csv)

Without a parish folder the tools still work, using the precentor folder for those things.
"""
import csv, functools, os, re

CORE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_parish = os.path.join(CORE, 'parish')
PARISH = _parish if os.path.isdir(_parish) else None
HOME = PARISH or CORE                       # where the parish's own files go

PARISH_TXT = os.path.join(HOME, 'parish.txt')
NOTES = os.path.join(HOME, 'chant_notes.csv')
SUNDAYS = os.path.join(HOME, 'sundays')
OUTPUT = os.path.join(HOME, 'output')
SITE = os.path.join(HOME, 'site')
LEGACY_HISTORY = os.path.join(HOME, 'legacy', 'history.csv')
CHANT_DIRS = [os.path.join(CORE, 'chants')] + ([os.path.join(PARISH, 'chants')] if PARISH else [])
# psalm texts: the general folder has the 1979 BCP words (unpointed unless the pointing may be published);
# a parish's own pointed copies, in parish/texts/, take their place
TEXT_DIRS = [os.path.join(CORE, 'texts')] + ([os.path.join(PARISH, 'texts')] if PARISH else [])
OWN_TEXTS = TEXT_DIRS[-1]                   # where pointing done in the browser is saved
ORIGINALS = os.path.join(OWN_TEXTS, 'originals')   # each text as it was before its first change in the browser

CATALOG_COLUMNS = ['Chant', 'Composer', 'Years', 'Key', 'Mode', 'Single/Double', 'Source', 'ACP Psalm']
NOTE_COLUMNS = ['Chant', 'Rating', 'Mood', 'Notes', 'Pin']    # Pin: favorite, to try, to check


def read(path):
    """A text file's contents (UTF-8)."""
    with open(path, encoding='utf-8') as file:
        return file.read()


def text_file(name):
    """The text a name refers to (e.g. Psalm_019): the parish's pointed copy if it has one."""
    for folder in reversed(TEXT_DIRS):
        path = os.path.join(folder, name + '.txt')
        if os.path.exists(path):
            return path
    return None


def text_names():
    """Every text, by name, from both folders."""
    out = set()
    for folder in TEXT_DIRS:
        if os.path.isdir(folder):
            out |= {name[:-4] for name in os.listdir(folder) if name.endswith('.txt')}
    return sorted(out)


def chant_file(name):
    for folder in reversed(CHANT_DIRS):           # a parish copy wins over the public one
        path = os.path.join(folder, name + '.ly')
        if os.path.exists(path):
            return path
    return None


def alias_rows():
    """The rows of each chants/aliases.csv: Alias, Chant, Shift, Source."""
    out = []
    for folder in CHANT_DIRS:
        path = os.path.join(folder, 'aliases.csv')
        if os.path.exists(path):
            with open(path, encoding='utf-8', newline='') as file:
                out += list(csv.DictReader(line for line in file if not line.startswith('#')))
    return out


@functools.lru_cache(maxsize=None)
def aliases():
    """{old name: (the chant it is, semitones)}: chants that were copies of others (chants/aliases.csv)."""
    out = {}
    for row in alias_rows():
        try:
            out[row['Alias'].strip()] = (row['Chant'].strip(), int(row.get('Shift') or 0))
        except ValueError:
            pass
    return out


SHIFT = re.compile(r'^(.*?)\s+(up|down)\s+(\d+)$', re.I)


def split_chant(name):
    """'Turle-2 down 2' -> ('Turle-2', -2); an old name stands for the chant it was a copy of:
    'Turle-5' -> ('Turle-2', -2)."""
    name = (name or '').strip()
    shift = 0
    match = SHIFT.match(name)
    if match:
        name, shift = match.group(1).strip(), int(match.group(3)) * (1 if match.group(2).lower() == 'up' else -1)
    base, extra = aliases().get(name, (name, 0))
    return base, shift + extra


def chant_name(base, shift=0):
    """('Turle-2', -2) -> 'Turle-2 down 2' (as a Sunday file writes it)."""
    return base if not shift else f"{base} {'up' if shift > 0 else 'down'} {abs(shift)}"


def canonical(name):
    """Any way of naming a chant -> the one way: 'Turle-5' -> 'Turle-2 down 2'."""
    return name if not name or name.startswith('tone:') or name in ('?', '???') else chant_name(*split_chant(name))


def _read(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8', newline='') as file:
        return list(csv.DictReader(file))


def catalog():
    """Every chant: the facts from each catalog.csv, plus your rating, mood, and notes."""
    rows, seen = [], {}
    for folder in CHANT_DIRS:
        for row in _read(os.path.join(folder, 'catalog.csv')):
            row = {column: row.get(column, '') for column in CATALOG_COLUMNS}
            row['private'] = folder != CHANT_DIRS[0]
            if row['Chant'] in seen:
                rows[seen[row['Chant']]] = row
            else:
                seen[row['Chant']] = len(rows)
                rows.append(row)
    notes = {row['Chant']: row for row in _read(NOTES)}
    for old, (chant, _) in aliases().items():          # notes kept under a chant's old name join its own
        if old in notes:
            n, old_notes = notes.setdefault(chant, {'Chant': chant}), notes.pop(old)
            for column in ('Rating', 'Notes'):
                if not (n.get(column) or '').strip():
                    n[column] = old_notes.get(column, '')
                elif column == 'Notes' and (old_notes.get(column) or '').strip() and old_notes[column].strip() not in n[column]:
                    n[column] = f"{n[column].strip()} ({old}: {old_notes[column].strip()})"
            for column in ('Mood', 'Pin'):
                tags = [tag.strip() for tag in re.split(r'[;,]', n.get(column) or '') if tag.strip()]
                tags += [tag.strip() for tag in re.split(r'[;,]', old_notes.get(column) or '') if tag.strip() and tag.strip() not in tags]
                n[column] = '; '.join(tags)
    for row in rows:
        n = notes.get(row['Chant'], {})
        for column in NOTE_COLUMNS[1:]:
            row[column] = n.get(column, '')
    return rows


def write_notes(rows):
    """rows: dicts with Chant, Rating, Mood, Notes, Pin."""
    os.makedirs(os.path.dirname(NOTES), exist_ok=True)
    with open(NOTES, 'w', encoding='utf-8', newline='') as file:
        writer = csv.DictWriter(file, NOTE_COLUMNS, extrasaction='ignore')
        writer.writeheader()
        for row in rows:
            if any((row.get(column) or '').strip() for column in NOTE_COLUMNS[1:]):
                writer.writerow(row)
