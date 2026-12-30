"""A change history for what the launcher saves, so any change can be undone with one click.

Every save Precentor makes (a Sunday, chant notes, a verse's pointing, an anthem's words, marking a
service as sung) is recorded at once as a git commit on this computer, with a one-line description. The
browser's Undo button reverts the latest one, and History lists the recent ones, each with its own Undo
(a revert: a new commit that puts things back, so nothing is ever lost). "Sync with GitHub" then only has
to bring in changes from GitHub and send these up.

What the tools make from those files (the parish's site/ and output/) is recorded too, as "generated"
commits that History leaves out; after an undo the browser is simply rebuilt.
"""
import os, re, subprocess, sys, threading, time

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import paths   # noqa: E402

GENERATED = 'Generated: '                  # commits of rebuilt pages and built PDFs, left out of History
MARK = 'Recorded by Precentor.'   # in the body of each change History lists (and only those)
MARKS = (MARK, 'Recorded by the chant browser.')   # and as it read before the rename
GENERATED_DIRS = ('site/', 'output/')      # rebuilt from the rest, so a clash in them doesn't matter
STALE = {}                                 # 'site': True when a sync took GitHub's copy of the generated pages
LOCK = threading.RLock()                   # one git command at a time (rebuilds run in the background)
WHO = ['-c', 'user.name=Precentor', '-c', 'user.email=precentor@localhost']   # if git doesn't know who you are


def git(folder, *args):
    """Run git in folder d -> (exit code, output). Waits a moment and tries again while another program holds
    git's lock (an editor checking the folder, say), so a save isn't left unrecorded."""
    for attempt in range(6):
        try:
            with LOCK:
                result = subprocess.run(['git'] + (WHO if not known(folder) else []) + list(args), cwd=folder,
                                   capture_output=True, text=True)
        except OSError:                                    # no git on this computer
            return 1, 'git is not installed'
        out = (result.stdout or '') + (result.stderr or '')
        if result.returncode == 0 or 'index.lock' not in out:
            return result.returncode, out
        time.sleep(0.5)
    return result.returncode, out


def names(out):
    """File names from git's -z output (names may have spaces)."""
    return [name for name in out.split('\0') if name]


_KNOWN = {}


def known(folder):
    if folder not in _KNOWN:
        try:
            result = subprocess.run(['git', 'config', 'user.email'], cwd=folder, capture_output=True, text=True)
            _KNOWN[folder] = bool(result.stdout.strip())
        except OSError:
            _KNOWN[folder] = True
    return _KNOWN[folder]


def ensure():
    """Start a history in the parish folder if it isn't a git repository yet (a local one: nothing is sent)."""
    if not paths.PARISH or is_repo(paths.PARISH):
        return
    if git(paths.PARISH, 'init', '-q')[0] == 0:
        git(paths.PARISH, 'add', '-A')
        git(paths.PARISH, 'commit', '-q', '-m', GENERATED + 'the history starts here')


def is_repo(folder):
    return bool(folder) and os.path.exists(os.path.join(folder, '.git'))      # a folder, or a file (a worktree, a submodule)


def repo_of(path):
    path = os.path.abspath(path)
    if paths.PARISH and path.startswith(os.path.abspath(paths.PARISH) + os.sep):
        return paths.PARISH if is_repo(paths.PARISH) else None
    return paths.CORE if is_repo(paths.CORE) else None


def record(files, message):
    """Commit just these files (they may be new, or deleted) with this description. Quietly does nothing
    outside git, or for a file git is told to ignore."""
    by_repo = {}
    for file in files:
        folder = repo_of(file)
        if folder:
            by_repo.setdefault(folder, []).append(os.path.relpath(file, folder))
    with LOCK:
        for folder, rel in by_repo.items():
            git(folder, 'add', '-A', '--', *rel)
            if git(folder, 'diff', '--cached', '--quiet', '--', *rel)[0] != 0:          # something to record
                git(folder, 'commit', '-q', '-m', message, '-m', MARK, '--', *rel)


def record_generated(what):
    """After a rebuild or a build: commit the parish's generated folders, out of the History list."""
    if not is_repo(paths.PARISH):
        return
    folders = [folder for folder in ('site', 'output') if os.path.isdir(os.path.join(paths.PARISH, folder))]
    if not folders:
        return
    with LOCK:
        git(paths.PARISH, 'add', '-A', '--', *folders)
        if git(paths.PARISH, 'diff', '--cached', '--quiet', '--', *folders)[0] != 0:
            git(paths.PARISH, 'commit', '-q', '-m', GENERATED + what, '--', *folders)


def repos():
    out = []
    for folder, name in ((paths.PARISH, 'parish'), (paths.CORE, 'precentor')):
        if is_repo(folder):
            out.append((folder, name))
    return out


def changes(limit=25):
    """The recent changes, newest first: [{repo, sha, time, message, pushed}]."""
    out = []
    for folder, name in repos():
        code, unpushed = git(folder, 'rev-list', '@{u}..HEAD')
        ahead = set(unpushed.split()) if code == 0 else set()
        code, log = git(folder, 'log', f'-{limit}', '--no-merges', '--fixed-strings', *[x for mark in MARKS for x in ('--grep', mark)],
                        '--format=%H%x09%ct%x09%s')
        for line in log.splitlines() if code == 0 else []:
            sha, time, msg = line.split('\t', 2)
            out.append({'repo': name, 'sha': sha, 'time': int(time), 'message': msg,
                        'pushed': bool(upstream(folder)) and sha not in ahead})
    out.sort(key=lambda change: -change['time'])
    return out[:limit]


def upstream(folder):
    return git(folder, 'rev-parse', '--abbrev-ref', '@{u}')[0] == 0


def undo(repo, sha):
    """Put back what that change changed, as a new change. Returns (ok, message)."""
    folder = dict((n, repo_folder) for repo_folder, n in repos()).get(repo)
    if not folder:
        return False, 'no such repository'
    if not re.fullmatch(r'[0-9a-f]{7,40}', str(sha)):          # a change's id, and nothing else, reaches git
        return False, 'no such change'
    code, body = git(folder, 'log', '-1', '--format=%B', sha, '--')
    if code != 0 or not any(mark in body for mark in MARKS):
        return False, 'only changes made in Precentor can be undone here'
    msg = body.strip().splitlines()[0]
    files = names(git(folder, 'diff-tree', '--no-commit-id', '--name-only', '-r', '-z', '--root', sha)[1])
    with LOCK:
        code, out = git(folder, 'revert', '--no-commit', sha)
        if code == 0 and git(folder, 'diff', '--cached', '--quiet', '--', *files)[0] == 0:
            git(folder, 'revert', '--abort')
            return False, 'that change has been undone already'
        if code == 0:
            base = msg.split(': ', 1)[1] if msg.startswith(('Undid: ', 'Redid: ')) else msg
            new = ('Redid: ' if msg.startswith('Undid: ') else 'Undid: ') + base       # an undo can be undone
            code, out = git(folder, 'commit', '-q', '-m', new, '-m', MARK, '--', *files)   # only what it touched
        if code != 0:
            git(folder, 'revert', '--abort')
            if 'would be overwritten' in out or 'local changes' in out:
                return False, ('that file has changes not yet recorded (made outside the browser?): '
                               'save them to GitHub first, then undo')
            return False, ('a later change touched the same lines, so this one cannot be undone by itself: '
                           'undo the later one first')
    return True, msg.strip()


def tools_only(folder):
    """Whether d is the precentor folder beside a parish folder: the tools, a public repository. Sync only brings
    its updates in, and sends nothing but changes made in Precentor itself (a public-domain chant, say), never
    whatever else lies in the folder."""
    core = os.path.abspath(paths.CORE)
    return bool(paths.PARISH) and os.path.abspath(folder) == core != os.path.abspath(paths.PARISH)


def to_send(folder):
    """The commits Sync would send from the repository in folder: in the tools' folder, only if every one of them was made in Precentor."""
    code, ahead = git(folder, 'rev-list', '@{u}..HEAD')
    shas = ahead.split() if code == 0 else []
    if shas and tools_only(folder):                       # (Sync's own merges of GitHub's updates carry no mark)
        code, bodies = git(folder, 'log', '--no-merges', '--format=%B%x00', '@{u}..HEAD')
        if code != 0 or not all(any(mark in body for mark in MARKS) for body in bodies.split('\0') if body.strip()):
            return []
    return shas


def pending():
    """Files changed but not recorded, and recorded changes not yet on GitHub, per repository (in the tools' folder,
    only what Sync would send)."""
    out = []
    for folder, name in repos():
        code, status = git(folder, 'status', '--porcelain', '-z')
        files = [entry[3:] for entry in names(status) if len(entry) > 3 and entry[2] == ' '] if code == 0 and not tools_only(folder) else []
        out.append({'repo': name, 'files': files, 'unpushed': len(to_send(folder)), 'online': upstream(folder)})
    return out


PROGRESS = {'done': 0, 'total': 0, 'step': ''}      # how far a sync has got, for the page's progress bar
SYNC_STEPS = 4                                        # for each folder: save, fetch, merge, send


def step(what):
    PROGRESS.update(done=min(PROGRESS['done'] + 1, PROGRESS['total'] or 1), step=what)


def sync(message):
    """Sync with GitHub: record anything changed by hand, bring in GitHub's changes, send ours. -> (ok, log)"""
    log = []
    with LOCK:
        return _sync(message, log)


def _sync(message, log):
    for folder, name in repos():
        step(f'{name}: saving what changed here')
        if sys.platform.startswith('win'):          # Windows has no "executable" flag: never record losing it
            git(folder, 'config', 'core.fileMode', 'false')
        code, status = git(folder, 'status', '--porcelain')
        if status.strip() and not tools_only(folder):          # the tools' folder: nothing is committed for you
            git(folder, 'add', '-A')
            git(folder, 'commit', '-q', '-m', message)
        if not upstream(folder):                                          # a history kept only on this computer
            log.append(f'{name}: kept on this computer only (no GitHub copy is set up for this folder)')
            PROGRESS['done'] += SYNC_STEPS - 1
            continue
        step(f'{name}: asking GitHub what is new')
        code, out = git(folder, 'fetch', '-q')
        if code != 0:
            return False, f'{name}: could not reach GitHub:\n{out.strip()}'
        code, before = git(folder, 'rev-list', '--count', 'HEAD..@{u}')
        step(f'{name}: bringing in the changes')
        code, out = git(folder, 'merge', '--no-edit', '-q', '@{u}')
        if code != 0:
            clash = names(git(folder, 'diff', '--name-only', '-z', '--diff-filter=U')[1])
            if clash and all(file.startswith(GENERATED_DIRS) for file in clash):
                git(folder, 'checkout', '--theirs', '--', *clash)       # they'll be rebuilt from the merged files
                git(folder, 'add', '--', *clash)
                code, out = git(folder, 'commit', '-q', '--no-edit')
                STALE['site'] = True
            if code != 0 and tools_only(folder) and 'would be overwritten' in out:
                return False, (f'{name}: the update changes files you have edited in the precentor folder by hand '
                               f'(Sync never sends those): put them aside, then sync again:\n{out.strip()}')
            if code != 0:
                git(folder, 'merge', '--abort')
                which = ', '.join(clash[:5]) if clash else ''
                return False, (f'{name}: could not bring in the changes from GitHub'
                               + (f' (the same lines were changed here and there: {which})' if which else '')
                               + f':\n{out.strip()}')
        came = int(before.strip() or 0) if before.strip().isdigit() else 0
        if came:
            log.append(f"{name}: brought in {came} change{'s' if came != 1 else ''} from GitHub")
            STALE['site'] = True                       # build the pages again with what came in
        code, ahead = git(folder, 'rev-list', '--count', '@{u}..HEAD')
        n = int(ahead.strip() or 0) if code == 0 else 0
        step(f'{name}: sending yours to GitHub')
        if n and tools_only(folder) and not to_send(folder):        # commits of your own to the tools: not sent from here
            log.append(f'{name}: {n} change(s) of your own to the tools, kept here (Sync sends only what '
                       'Precentor saved there)')
            continue
        if n:
            code, out = git(folder, 'push', '-q')
            if code != 0 and folder == paths.CORE and paths.PARISH:      # the tools are someone else's: bringing in is enough
                log.append(f'{name}: {n} change(s) of your own to the tools, kept here (GitHub would not take them)')
                continue
            if code != 0:
                return False, f'{name}: could not send to GitHub:\n{out.strip()}'
            log.append(f"{name}: {n} change{'s' if n != 1 else ''} saved to GitHub")
    return True, '\n'.join(log) or 'Already in sync with GitHub.'


def describe_notes(before, after):
    """'Chant notes: Goss-1 pin, Turle rating' from the rows before and after a save."""
    old = {row.get('Chant'): row for row in before}
    bits = []
    for row in after:
        old_row = old.pop(row.get('Chant'), {})
        what = [column.lower() for column in ('Rating', 'Mood', 'Notes', 'Pin') if (old_row.get(column) or '') != (row.get(column) or '')]
        if what:
            bits.append(f"{row.get('Chant')} {', '.join(what)}")
    bits += [f'{chant} removed' for chant in old]
    if not bits:
        return 'Chant notes'
    return 'Chant notes: ' + '; '.join(bits[:3]) + (f' and {len(bits) - 3} more' if len(bits) > 3 else '')
