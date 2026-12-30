"""Facts read straight from a chant's LilyPond file: key, mode, single/double/quadruple, soprano range, notes for playback."""
import os, re, sys
TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
from chantparse import load_chant      # noqa: E402

NAMES = ['C', 'C♯', 'D', 'E♭', 'E', 'F', 'F♯', 'G', 'A♭', 'A', 'B♭', 'B']


def key_label(tonic, mode):
    match = re.match(r'([a-g])(is|es|s)?', tonic)
    acc = {'is': '♯', 'es': '♭', 's': '♭', None: ''}[match.group(2)]
    return match.group(1).upper() + acc, mode


def first(x):
    return x[0] if isinstance(x, list) else x


def info(path, text=None):
    """The facts of the chant file at path (or of text, a chant not yet saved)."""
    chant = load_chant(text, is_text=True) if text is not None else load_chant(path)
    tonic, mode = chant['key'] or ('c', 'major')
    voices = {}
    for voice, (notes, sections) in chant['voices'].items():
        events, starts = [], {}
        for n in notes:
            for head in (n if isinstance(n, list) else [n]):
                events.append([head.midi, float(head.start), float(head.dur)])
                if head.section >= 1:
                    starts[head.section] = min(starts.get(head.section, head.start), head.start)
        voices[voice] = {'events': events, 'sections': sections, 'phrases': [float(starts[key]) for key in sorted(starts)]}
    melody = voices.get('S_notes') or voices.get('Unison_notes') or next(iter(voices.values()))
    sop = [event[0] for event in melody['events']]
    name = lambda midi: NAMES[midi % 12] + str(midi // 12 - 1)
    key, mode_name = key_label(tonic, mode)
    return {
        'key': key, 'mode': mode_name,
        'double': len(melody['sections']) >= 4,        # a double or a quadruple: more than one verse to the chant
        'quad': len(melody['sections']) >= 8,          # a quadruple chant: four verses
        'phrases': melody['phrases'],   # where each phrase after the first starts, in whole notes: Play breathes there
        'range': [name(min(sop)), name(max(sop))] if sop else None,
        'voices': {voice: data['events'] for voice, data in voices.items()},
    }
