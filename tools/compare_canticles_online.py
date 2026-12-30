#!/usr/bin/env python3
"""Compare the canticle words in reference/bcp1979_canticles.json with bcponline.org, word by word.

    python tools/compare_canticles_online.py

check_texts.py holds texts/Canticle_*.txt to reference/bcp1979_canticles.json; this script checks that reference
against bcponline.org's Daily Office pages (Morning Prayer Rite One for Canticles 1-7, Rite Two for 8-21). It needs
the network, so it is not part of the unit tests.

The asterisks and line breaks are left out and the quote marks made straight; everything else (words, capitals,
punctuation) is compared. bcponline's pages also hold what the reference leaves out on purpose: each canticle's
citation and rubrics, the section headings of Canticles 1 and 12, the Gloria Patri, page headers, and the text that
follows the last canticle on each page. Those show up as "only on bcponline" and are expected. Anything else printed
is a real difference to look up in the printed book.
"""
import html, json, os, re, difflib, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = {'mp1': range(1, 8), 'mp2': range(8, 22)}
REF = json.load(open(os.path.join(ROOT, 'reference', 'bcp1979_canticles.json'), encoding='utf-8'))


def page_lines(name):
    raw = urllib.request.urlopen(f'https://www.bcponline.org/DailyOffice/{name}.html', timeout=60).read()
    text = html.unescape(re.sub(r'<[^>]+>', ' ', raw.decode('latin-1')))
    return [line.strip() for line in text.split('\n') if line.strip()]


def words(text):
    text = text.replace('*', ' ').replace('’', "'").replace('‘', "'").replace('“', '"').replace('”', '"')
    return text.split()


def main():
    found = 0
    for name, numbers in PAGES.items():
        lines = page_lines(name)
        starts = {}
        for n in numbers:
            title = REF[str(n)]['title'].lower()
            # a canticle's heading line: its title followed, after a run of spaces, by its Latin name
            hits = [i for i, line in enumerate(lines) if title in line.lower() and re.search(r'\S\s{3,}\S', line)]
            if not hits:
                raise SystemExit(f'Canticle {n}: heading not found on {name}.html')
            starts[n] = hits[0]
        order = sorted(starts.values())
        for n in numbers:
            i = starts[n]
            later = [j for j in order if j > i]
            body = [line for line in lines[i + 1:later[0] if later else i + 80]
                    if not re.match(r'^(\d+\s+)?Morning Prayer I+(\s+\d+)?$', line)]
            web = words(' '.join(body))
            ref = words(' '.join(verse['text'] for verse in REF[str(n)]['verses']))
            print(f'Canticle {n}, {REF[str(n)]["title"]}')
            for tag, web_start, web_end, ref_start, ref_end in difflib.SequenceMatcher(None, web, ref, autojunk=False).get_opcodes():
                if tag == 'delete':
                    print('   only on bcponline:', ' '.join(web[web_start:web_end])[:160])
                elif tag != 'equal':
                    found += 1
                    print(f'   DIFFERENCE: bcponline "{" ".join(web[web_start:web_end])}", reference "{" ".join(ref[ref_start:ref_end])}"')
    print(f'\n{found} differences in the words of the canticles')


if __name__ == '__main__':
    main()
