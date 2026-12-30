#!/usr/bin/env python3
"""Check the pointed texts: every file reads, and its words match the 1979 BCP exactly.

    python tools/check_texts.py              # all files in texts/
    python tools/check_texts.py texts/Psalm_019.txt

Pointing (| . * = † —) and quote style are ignored; words, spelling, capitals, and punctuation are compared.
"""
import json, os, re, sys, glob

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import pointed      # noqa: E402

# places where the reference transcription (bcponline.org) is itself wrong; the text files follow the printed book
KNOWN_REFERENCE_SLIPS = {('Psalm_089_Part_1.txt', 18)}

BCP = json.load(open(os.path.join(ROOT, 'reference', 'bcp1979.json'), encoding='utf-8'))


def words_of_txt(lines):
    toks = [token for line in lines for token in pointed.tokens(line['text']) if token not in ('|', '.', '*', '—')]
    out = []
    for token in toks:
        token = token.replace('=', '')
        if out and out[-1].endswith('-') and token.startswith('-'):      # split word: re- | -vives
            out[-1] = out[-1][:-1] + token[1:]
        elif out and out[-1].endswith('-') and out[-1] != '-':       # hyphenated word: loving- | kindness
            out[-1] = out[-1] + token
        else:
            out.append(token)
    return out


def norm(words):
    text = ' '.join(words)
    text = text.replace('“', '"').replace('”', '"').replace('‘', "'").replace('’', "'")
    text = text.replace('"', '').replace(" ' ", ' ')
    text = re.sub(r"(?<![A-Za-z])'|'(?![A-Za-z])", '', text)      # quote marks, keep apostrophes inside words
    text = text.replace(' *', '')
    text = re.sub(r"LORD'S\b", "LORD's", text)
    return re.sub(r'\s+', ' ', text).strip()


CANTICLES = json.load(open(os.path.join(ROOT, 'reference', 'bcp1979_canticles.json'), encoding='utf-8'))


def reference(fname):
    canticle = re.match(r'Canticle_(\d+)\.txt$', fname)
    if canticle:
        cant = CANTICLES.get(str(int(canticle.group(1))))
        return {verse['n']: verse['text'] for verse in cant['verses']} if cant else None
    match = re.match(r'Psalm_(\d+)(?:_Part_(\w+)|_V_(\w+))?\.txt$', fname)
    if not match:
        return None
    psalm = BCP.get(str(int(match.group(1))))
    if not psalm:
        return None
    verses = psalm['verses']
    if match.group(2):
        verses = [verse for verse in verses if str(verse.get('part')) == match.group(2)]
    if match.group(3):
        verses = [verse for verse in verses if verse.get('section') == match.group(3)]
    return {verse['n']: verse['text'] for verse in verses}


def verse_problems(filename, verse, ref='look it up'):
    """What's wrong with one pointed verse of a text (by its file name, Psalm_085.txt): one * and the BCP's words."""
    ref = reference(filename) if ref == 'look it up' else ref
    out = []
    stars = sum(1 for line in verse['lines'] for token in pointed.tokens(line['text']) if token == '*')
    if stars != 1:
        out.append(f'v. {verse["n"]}: {stars} asterisks (should be 1)')
    if any(token in ('-', '–') for line in verse['lines'] for token in pointed.tokens(line['text'])):
        out.append(f'v. {verse["n"]}: a hyphen standing alone. To divide a word, put the hyphen on both halves, with the mark '
                   'between them: magni- . -fy (two notes of one bar) or re- | -joiced (across a bar line)')
    if ref is not None:
        if verse['n'] not in ref:
            return out + [f'v. {verse["n"]}: not in the BCP for this psalm']
        ours, theirs = norm(words_of_txt(verse['lines'])), norm(ref[verse['n']].split())
        if ours != theirs and (filename, verse['n']) not in KNOWN_REFERENCE_SLIPS:
            our_words, their_words = ours.split(), theirs.split()
            i = next((index for index in range(min(len(our_words), len(their_words))) if our_words[index] != their_words[index]), min(len(our_words), len(their_words)))
            out.append(f'v. {verse["n"]}: "{" ".join(our_words[max(0, i - 3):i + 4])}"  — BCP: "{" ".join(their_words[max(0, i - 3):i + 4])}"')
    return out


def check(path):
    problems = []
    try:
        doc = pointed.load(path)
    except Exception as error:
        return [f'cannot read: {error}']
    ref = reference(os.path.basename(path))
    nums = [verse['n'] for verse in doc['verses']]
    if nums != sorted(nums) or len(set(nums)) != len(nums):
        problems.append('verse numbers out of order or repeated')
    for verse in doc['verses']:
        problems += verse_problems(os.path.basename(path), verse, ref)
    if ref is not None:
        missing = sorted(set(ref) - set(nums))
        if missing and 'unpointed' not in ' '.join(doc['comments']).lower():
            problems.append('verses missing: ' + ', '.join(map(str, missing)))
    return problems


def main():
    import paths as P
    paths = sys.argv[1:] or [file for folder in P.TEXT_DIRS for file in sorted(glob.glob(os.path.join(folder, '*.txt')))]
    bad = 0
    for path in paths:
        problems = check(path)
        if problems:
            bad += 1
            print(os.path.basename(path))
            for x in problems:
                print('   ' + x)
    print(f'{len(paths)} files checked, {bad} with something to look at')


if __name__ == '__main__':
    main()
