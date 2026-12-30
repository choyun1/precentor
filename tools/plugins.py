"""Plugins: things one parish adds to the planner without changing the tools.

A plugin is a folder in parish/plugins/ (say parish/plugins/newsletter/) with up to three files:

    plugin.txt    what it adds to the plain-text files, so they still read without it:
                      sunday keys:     flowers, flowers by    # extra lines a Sunday file may have
                      order settings:  newsletter heading     # extra lines under an order of service
    plugin.py     Python, run by the launcher:
                      ROUTES = {'/api/newsletter': handler}   # handler(data, ctx) -> dict, answered as JSON
                      def data(): return {...}                # handed to the page as SV.plugins['newsletter']
                      def library(rows): return rows          # the music library as the planner shows it
                                                              # (tools/library.py): change or add to its rows
                      def library_files(): return [...]       # PDFs it looks after (Look for new PDFs skips them)
    plugin.js     JavaScript added to the Precentor page. It can add to the Service planner through
                  PLUGINS.cards (functions returning a card's HTML, shown under the rest of the service),
                  PLUGINS.rows (more rows at the end of the rest of the service), PLUGINS.changed (called
                  when the service changes) and PLUGINS.reset (called when another day is opened). A plugin's
                  Sunday keys are kept in B.extra[key] (a string; several lines joined by newlines).

The order settings are read into service.META[order][setting]. The folder is put on sys.path, so a
plugin can keep more modules beside plugin.py. ctx gives handlers safe_name(name), root (the precentor folder),
record(files, message) (to record a change for Undo) and rebuild() (to rebuild the page).
"""
import importlib.util, os, sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import paths   # noqa: E402


def folders():
    folder = os.path.join(paths.PARISH, 'plugins') if paths.PARISH else None
    if not folder or not os.path.isdir(folder):
        return []
    return [os.path.join(folder, name) for name in sorted(os.listdir(folder))
            if os.path.isdir(os.path.join(folder, name)) and not name.startswith(('.', '_'))]


def _manifest(folder):
    out = {}
    path = os.path.join(folder, 'plugin.txt')
    if os.path.exists(path):
        for line in paths.read(path).splitlines():
            key, sep, value = line.split('#', 1)[0].partition(':')
            if sep:
                out[key.strip().lower()] = [x.strip().lower() for x in value.split(',') if x.strip()]
    return out


def sunday_keys():
    return {key for folder in folders() for key in _manifest(folder).get('sunday keys', [])}


def order_settings():
    return {key for folder in folders() for key in _manifest(folder).get('order settings', [])}


_modules = None
ERRORS = {}                  # plugins that failed to load: {name: what went wrong}


def modules():
    """{name: module} of the plugins that have a plugin.py. One that fails to load is left out (and noted in
    ERRORS); the others still load."""
    global _modules
    if _modules is None:
        _modules = {}
        for folder in folders():
            path = os.path.join(folder, 'plugin.py')
            if not os.path.exists(path):
                continue
            if folder not in sys.path:
                sys.path.insert(0, folder)
            name = os.path.basename(folder)
            try:
                spec = importlib.util.spec_from_file_location(f'precentor_plugin_{name}', path)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
            except Exception as error:
                ERRORS[name] = f'{type(error).__name__}: {error}'
                sys.stderr.write(f'  plugin {name} did not load: {ERRORS[name]}\n')
                continue
            _modules[name] = mod
    return _modules


def routes():
    return {path: handler for module in modules().values() for path, handler in getattr(module, 'ROUTES', {}).items()}


def data():
    out = {}
    for name, module in modules().items():
        if hasattr(module, 'data'):
            try:
                out[name] = module.data()
            except Exception as error:                       # a broken plugin shouldn't stop the page
                out[name] = {'error': str(error)}
    out.update({name: {'error': err} for name, err in ERRORS.items()})
    return out


def scripts():
    """The plugins' JavaScript, to add to the page."""
    out = []
    for folder in folders():
        path = os.path.join(folder, 'plugin.js')
        if os.path.exists(path):
            out.append(f'// plugin: {os.path.basename(folder)}\n' + paths.read(path))
    return '\n'.join(out)
