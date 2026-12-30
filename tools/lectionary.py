#!/usr/bin/env python3
"""Which day of the church year a date is, and the psalm the Revised Common Lectionary appoints for it.

    python tools/lectionary.py 2026-11-08          # one date
    python tools/lectionary.py 2026-11-08 8        # the next 8 Sundays from that date

The psalm table is reference/rcl_psalms.csv (Episcopal edition, 1979 BCP numbering).
"""
import csv, datetime as dt, os, re, sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
ONE = dt.timedelta(days=1)


def easter(y):
    """Gregorian Easter, by the anonymous Gregorian algorithm (the Meeus/Jones/Butcher algorithm). Its
    one-letter names are the algorithm's own, kept so the two can be compared."""
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return dt.date(y, month, day)


def sunday_on_or_after(day):
    return day + dt.timedelta(days=(6 - day.weekday()) % 7)


def advent1(year):
    """First Sunday of Advent: the Sunday from 27 November to 3 December."""
    return sunday_on_or_after(dt.date(year, 11, 27))


def lect_year(day):
    """A, B, or C: the year that began on the First Sunday of Advent before (or on) this date."""
    year = day.year if day >= advent1(day.year) else day.year - 1
    return 'ABC'[(year + 1) % 3 - 1] if (year + 1) % 3 else 'C'


NAMES = {
    'advent': 'Advent {n}', 'christmas_sunday1': 'First Sunday after Christmas',
    'christmas_sunday2': 'Second Sunday after Christmas', 'epiphany1': 'First Sunday after the Epiphany (Baptism of Our Lord)',
    'epiphany_last': 'Last Sunday after the Epiphany', 'lent': 'Lent {n}', 'palm_sunday': 'Palm Sunday',
    'easter': 'Easter Day', 'pentecost': 'Day of Pentecost', 'trinity': 'Trinity Sunday', 'easter_n': 'Easter {n}',
    'christmas_eve': 'Christmas Eve',
}


def day_of(day):
    """-> (key, label) for a date: Sundays plus the principal fixed and movable feasts."""
    year = day.year
    easter_day = easter(year)
    fixed = {(12, 24): ('christmas_eve', 'Christmas Eve'), (12, 25): ('christmas_day', 'Christmas Day'),
             (1, 1): ('holy_name', 'The Holy Name'), (1, 6): ('epiphany', 'The Epiphany'),
             (2, 2): ('presentation', 'The Presentation'),
             (8, 6): ('transfiguration', 'The Transfiguration'), (11, 1): ('all_saints', "All Saints' Day")}
    pat = PARISH.get('patronal')
    if pat:
        month_day, key, *name = pat.split()
        month, day_of_month = (int(x) for x in month_day.split('-'))
        fixed[(month, day_of_month)] = (key, ' '.join(name) + ' (patronal)')
    movable = {easter_day - dt.timedelta(days=46): ('ash_wednesday', 'Ash Wednesday'),
               easter_day - dt.timedelta(days=3): ('maundy_thursday', 'Maundy Thursday'),
               easter_day - dt.timedelta(days=2): ('good_friday', 'Good Friday'),
               easter_day - ONE: ('easter_vigil', 'The Great Vigil of Easter'),
               easter_day + dt.timedelta(days=39): ('ascension', 'Ascension Day')}
    if day in movable:
        return movable[day]
    if (day.month, day.day) in fixed and not (day.month == 12 and day.day == 24):
        return fixed[(day.month, day.day)]
    if day.weekday() != 6:
        if (day.month, day.day) in fixed:
            return fixed[(day.month, day.day)]
        return None, day.strftime('%A')
    # Sundays
    advent_1 = advent1(year)
    if day >= advent_1:
        n = (day - advent_1).days // 7 + 1
        if day < dt.date(year, 12, 25):
            return f'advent{n}', f'Advent {n}'
        return 'christmas_sunday1', 'First Sunday after Christmas'
    if day < dt.date(year, 1, 6):
        return ('christmas_sunday1', 'First Sunday after Christmas') if day.day <= 1 else \
               ('christmas_sunday2', 'Second Sunday after Christmas')
    ash = easter_day - dt.timedelta(days=46)
    if day < ash:
        ep1 = sunday_on_or_after(dt.date(year, 1, 7))
        if day == ash - dt.timedelta(days=3):
            return 'epiphany_last', 'Last Sunday after the Epiphany'
        n = (day - ep1).days // 7 + 1
        label = 'First Sunday after the Epiphany' if n == 1 else f'Epiphany {n}'
        return f'epiphany{n}', label
    if day < easter_day:
        n = (day - (ash + dt.timedelta(days=4))).days // 7 + 1
        return ('palm_sunday', 'Palm Sunday') if n == 6 else (f'lent{n}', f'Lent {n}')
    if day == easter_day:
        return 'easter', 'Easter Day'
    if day < easter_day + dt.timedelta(days=49):
        n = (day - easter_day).days // 7 + 1
        return f'easter{n}', f'Easter {n}'
    if day == easter_day + dt.timedelta(days=49):
        return 'pentecost', 'Day of Pentecost'
    if day == easter_day + dt.timedelta(days=56):
        return 'trinity', 'Trinity Sunday'
    # Propers: Proper n is the Sunday closest to 11 May + 7(n-1) days
    for n in range(1, 30):
        anchor = dt.date(year, 5, 11) + dt.timedelta(days=7 * (n - 1))
        if abs((day - anchor).days) <= 3:
            return f'proper{n}', f'Proper {n}'
    return None, 'Sunday'


def load_parish():
    """parish.txt: the settings specific to one church (name, track, patronal feast, Christmas psalms)."""
    out = {'name': '', 'track': '2'}
    import paths
    path = paths.PARISH_TXT
    if os.path.exists(path):
        for line in paths.read(path).splitlines():
            line = re.sub(r'#(?!(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b).*', '', line).strip()   # a comment (not a color: #6aa84f)
            if ':' in line:
                key, value = line.split(':', 1)
                out[key.strip().lower()] = value.strip()
    return out


PARISH = load_parish()


def not_observed():
    """parish.txt "not observed:": what the parish has removed from Coming up. A feast's key (holy_name) leaves that
    weekday feast out every year; a date (2027-01-03) leaves out that one day. A Sunday is never left out by a key,
    and a day that already has a service planned is always kept."""
    return [key for key in re.split(r'[,\s]+', PARISH.get('not observed', '')) if key]


def set_observed(what, observed, path=None):
    """Put a feast (key) or a day (YYYY-MM-DD) back in Coming up, or remove it: rewrite parish.txt's "not observed:"
    line (adding it, with a note, the first time; days already past are dropped). -> the new list."""
    import paths
    if not re.fullmatch(r'[a-z0-9_]+|\d{4}-\d{2}-\d{2}', what or ''):
        raise ValueError(f'no feast or day {what!r}')
    path = path or paths.PARISH_TXT
    today = dt.date.today().isoformat()
    keys = [key for key in not_observed() if key != what and not (re.fullmatch(r'\d{4}-\d{2}-\d{2}', key) and key < today)]
    keys += [] if observed else [what]
    line = ('not observed:  ' + ', '.join(keys)).rstrip()
    text = paths.read(path) if os.path.exists(path) else ''
    if re.search(r'(?m)^not observed:.*$', text):
        text = re.sub(r'(?m)^not observed:.*$', lambda match: line, text)
    else:
        text = text.rstrip('\n') + ('\n' if text.strip() else '') + \
            "# Removed from Coming up: a feast's key (holy_name) every year, or a date (2027-01-03) just that day.\n" + line + '\n'
    with open(path, 'w', encoding='utf-8') as file:
        file.write(text)
    PARISH['not observed'] = ', '.join(keys)
    return keys
HOUSE = {}
for _day_key, _default in (('christmas_eve', 'christmas1 christmas2 christmas3'), ('christmas_day', 'christmas1 christmas2 christmas3')):
    _order = PARISH.get(_day_key, _default).split()
    HOUSE[_day_key] = (_order[0], _order[1:])


def table():
    path = os.path.join(ROOT, 'reference', 'rcl_psalms.csv')
    rows = {}
    if os.path.exists(path):
        for row in csv.DictReader(open(path, encoding='utf-8')):
            for year in row['year']:
                rows[(row['day'], year)] = row
    return rows


# ------------------------------------------------------------------ links to the Episcopal Church's lectionary
SITE = 'https://lectionary.episcopalchurch.org'
_links = None


def links():
    """reference/lectionary_links.csv: (key, year) -> the site's page number for that day (filled in by
    tools/lectionary_links.py, which reads the site's month pages)."""
    global _links
    if _links is None:
        path = os.path.join(ROOT, 'reference', 'lectionary_links.csv')
        _links = {(row['key'], row['year']): row['post'] for row in csv.DictReader(open(path, encoding='utf-8'))} \
            if os.path.exists(path) else {}
    return _links


def links_signature():
    """Which version of the link table Precentor was built with (so the launcher can tell)."""
    import hashlib
    path = os.path.join(ROOT, 'reference', 'lectionary_links.csv')
    return hashlib.md5(open(path, 'rb').read()).hexdigest()[:12] if os.path.exists(path) else ''


def office_year(day):
    """The Daily Office year, I or II: Year One begins at Advent before an odd-numbered year."""
    year = day.year + 1 if day >= advent1(day.year) else day.year
    return 'I' if year % 2 else 'II'


def link(day, key=None):
    """The page for this date on lectionary.episcopalchurch.org: the day itself when its page number is
    known, else that month's calendar."""
    if key is None:
        key = day_of(day)[0]
    key = {'christmas_eve': 'christmas_day'}.get(key, key)        # the site keeps Christmas Eve under Christmas Day I
    post = links().get((key, lect_year(day))) if key else None
    if post:
        from urllib.parse import quote
        return f'{SITE}/lectionary-post/{post}?date={day.isoformat()}&year=' + quote(f'Year {lect_year(day)} / {office_year(day)}', safe='')
    return f'{SITE}/{day.year}/{day.month}'


# ------------------------------------------------------------- liturgical colors
# The customary colors of the Episcopal Church, by season, with the feasts that take their own.
# A parish changes any of them in parish.txt:
#     season_colors: advent = purple, easter = gold      # advent christmas epiphany lent holy_week easter pentecost
#     day_colors:    good_friday = red, all_saints = green   # by the day's key (as in reference/rcl_psalms.csv)
#     color_shades:  blue = #3c5aa6                       # how each color is drawn
SEASON_COLORS = {'advent': 'blue', 'christmas': 'white', 'epiphany': 'green', 'lent': 'purple',
                 'holy_week': 'red', 'easter': 'white', 'pentecost': 'green'}
_WHITE = ('christmas_eve christmas_day holy_name epiphany epiphany1 epiphany_last presentation annunciation '
          'easter_vigil easter ascension trinity transfiguration all_saints proper29 visitation st_mary_the_virgin '
          'nativity_of_st_john_baptist st_john confession_of_st_peter conversion_of_st_paul st_joseph '
          'st_mary_magdalene st_michael_and_all_angels thanksgiving')
_RED = ('palm_sunday palm_sunday_palms monday_holy_week tuesday_holy_week wednesday_holy_week maundy_thursday '
        'pentecost pentecost_vigil holy_innocents st_stephen st_andrew st_thomas st_matthias st_mark '
        'st_philip_and_st_james st_barnabas st_peter_and_st_paul st_james st_bartholomew holy_cross st_matthew '
        'st_luke st_simon_and_st_jude st_james_of_jerusalem')
DAY_COLORS = dict([(key, 'white') for key in _WHITE.split()] + [(key, 'red') for key in _RED.split()] +
                  [('ash_wednesday', 'purple'), ('good_friday', 'black'), ('holy_saturday', 'black')])
SHADES = {'blue': '#3d5a9e', 'purple': '#674ea7', 'white': '#ffffff', 'gold': '#f1c232', 'green': '#6aa84f',
          'red': '#cc0000', 'black': '#000000', 'rose': '#e6a5b8'}


def _pairs(text):
    return {key.strip().lower(): x.strip() for key, x in (pair.split('=', 1) for pair in text.split(',') if '=' in pair)}


def season(day):
    """advent, christmas, epiphany, lent, holy_week, easter, or pentecost (the season after Pentecost)."""
    year, easter_day = day.year, easter(day.year)
    if day >= advent1(year):                       # Christmas from Christmas Eve, unless the 24th is Advent 4, a Sunday
        return 'advent' if day < dt.date(year, 12, 24) or (day == dt.date(year, 12, 24) and day.weekday() == 6) else 'christmas'
    if day < dt.date(year, 1, 6):
        return 'christmas'
    if day < easter_day - dt.timedelta(days=46):
        return 'epiphany'
    if day < easter_day - dt.timedelta(days=7):
        return 'lent'
    if day < easter_day - ONE:
        return 'holy_week'
    if day < easter_day + dt.timedelta(days=49):
        return 'easter'
    return 'pentecost' if day > easter_day + dt.timedelta(days=49) else 'easter'


def color(day, key=None):
    """The liturgical color of a date: its feast's, else its season's (parish.txt can change either)."""
    if key is None:
        key = day_of(day)[0]
    days = dict(DAY_COLORS, **_pairs(PARISH.get('day_colors', '')))
    if key is None and (day.month, day.day) == (12, 24):    # a weekday Christmas Eve (a Sunday the 24th is Advent 4)
        key = 'christmas_eve'
    if key and key in days:
        return days[key]
    seasons = dict(SEASON_COLORS, **_pairs(PARISH.get('season_colors', '')))
    return seasons.get(season(day), 'green')


def shades():
    """{color: '#rrggbb'}"""
    def six(shade):                                   # '#fff' -> '#ffffff'
        shade = shade.lstrip('#')
        return '#' + (''.join(digit * 2 for digit in shade) if len(shade) == 3 else shade).lower()
    return dict(SHADES, **{key: six(value) for key, value in _pairs(PARISH.get('color_shades', '')).items()})


def appointed(day, rows=None, key=None):
    """-> dict(date, key, label, year, psalm, alt) for a date (or for another day kept on it: key='christmas_eve'
    for a Christmas Eve that falls on Advent 4)."""
    rows = rows if rows is not None else table()
    key, label = (key, NAMES.get(key, key.replace('_', ' ').title())) if key else day_of(day)
    year = lect_year(day)
    if key in HOUSE:
        main, others = HOUSE[key]
        row = rows.get((main, year))
        alts = [rows[(other, year)]['psalm'] for other in others if (other, year) in rows]
        return {'date': day.isoformat(), 'key': key, 'label': label, 'year': year,
                'psalm': row['psalm'] if row else None, 'alt': alts}
    row = rows.get((key, year)) if key else None
    return {'date': day.isoformat(), 'key': key, 'label': label, 'year': year,
            'psalm': row['psalm'] if row else None,
            'alt': [alt.strip() for alt in row['alt'].split('|') if alt.strip()] if row and row.get('alt') else []}


def main():
    day = dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else dt.date.today()
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    rows = table()
    if n > 1:
        day = sunday_on_or_after(day)
    for i in range(n):
        appointed_day = appointed(day + dt.timedelta(days=7 * i), rows)
        fmt = lambda psalm: ('Psalm ' + psalm) if psalm and psalm[0].isdigit() else (psalm or '?')
        if appointed_day['key'] and appointed_day['key'].startswith('proper') and appointed_day['alt']:
            # the table's order: Track 1's psalm, Track 2's, then the others (Track 1's alternatives, nearly always)
            what = f"Track 1: {fmt(appointed_day['psalm'])}" + ''.join(f' or {fmt(x)}' for x in appointed_day['alt'][1:]) + \
                   f"   Track 2: {fmt(appointed_day['alt'][0])}"
        else:
            what = fmt(appointed_day['psalm']) + ''.join(f'  or {fmt(x)}' for x in appointed_day['alt'])
        print(f"{appointed_day['date']}  {appointed_day['label']:<38} Year {appointed_day['year']}  {what}")


if __name__ == '__main__':
    main()
