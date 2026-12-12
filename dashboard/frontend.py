"""Serve the native browser shell and its packaged Vite entry without SQL."""

import json
import logging
from pathlib import Path, PurePosixPath

from flask import Blueprint, current_app, make_response, render_template, request, url_for

from dashboard.api_validation import identifier
from dashboard.observability import log_event, request_id
from dashboard.version import APP_VERSION


blueprint = Blueprint('frontend', __name__, url_prefix='/app')
NATIVE_CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
    "connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)
# Static files are typed by extension, so the suffix decides whether a link can execute or style the page.
SCRIPT_SUFFIXES = ('.js',)
# Each shell loads only its own Vite entry (web/vite.config.js) and that entry's static closure.
SHELL_ENTRIES = {
    'app/index.html': 'src/entry-overview.js',
    'app/execution.html': 'src/entry-execution.js',
    'app/history.html': 'src/entry-history.js',
}


def _entry_assets(entry_key):
    root = Path(current_app.static_folder) / 'app'
    try:
        manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    except RecursionError:
        # The decoder recurses into nested JSON: a deeply nested manifest is a bad build too.
        raise ValueError('Invalid build manifest') from None
    if not isinstance(manifest, dict):
        raise ValueError('Invalid build manifest')
    styles, preloads, seen, checked = [], [], set(), set()

    def asset(filename, suffixes):
        if not isinstance(filename, str) or not filename:
            raise ValueError('Invalid asset name')
        path = PurePosixPath(filename)
        if path.is_absolute() or '..' in path.parts or '\\' in filename or ':' in filename:
            raise ValueError('Invalid asset path')
        if path.suffix.lower() not in suffixes:
            raise ValueError('Invalid asset type')
        if not (root / filename).is_file():
            raise ValueError('Missing build asset')
        return url_for('static', filename=f'app/{filename}')

    def name(key):
        # Checked before any set lookup: a list or object here must fail as a bad build, not a TypeError.
        if not isinstance(key, str):
            raise ValueError('Invalid chunk name')
        return key

    def chunk_of(key):
        chunk = manifest[key]
        if not isinstance(chunk, dict):
            raise ValueError('Invalid build chunk')
        dependencies = [chunk.get(name, []) for name in ('css', 'imports', 'dynamicImports')]
        if not all(isinstance(value, list) for value in dependencies):
            raise ValueError('Invalid chunk dependencies')
        return chunk, *dependencies

    # Both walks keep their own stack rather than recursing (R-10 of the 12 December review), so a long chain of
    # chunks is a bad build like any other, not an exhausted recursion limit.
    def check(key):
        # A chunk loaded later by import(): the same type and path rules, but it is neither linked nor preloaded.
        pending = [key]
        while pending:
            key = pending.pop()
            if name(key) in checked:
                continue
            checked.add(key)
            chunk, css, imports, dynamic = chunk_of(key)
            asset(chunk['file'], SCRIPT_SUFFIXES)
            for filename in css:
                asset(filename, ('.css',))
            pending.extend(reversed([*imports, *dynamic]))

    def visit(key):
        # Depth first, in the order Vite links them: a chunk's stylesheets when it is reached, then its static
        # imports, then its lazy chunks are checked and its own script is preloaded (the entry is the module script).
        def enter(key):
            seen.add(key)
            chunk, css, imports, dynamic = chunk_of(key)
            script = asset(chunk['file'], SCRIPT_SUFFIXES)
            for filename in css:
                stylesheet = asset(filename, ('.css',))
                if stylesheet not in styles:
                    styles.append(stylesheet)
            stack.append((key, script, iter(imports), dynamic))

        stack, done = [], object()
        enter(name(key))
        while True:
            current, script, imports, dynamic = stack[-1]
            dependency = next(imports, done)
            if dependency is not done:
                if name(dependency) not in seen:
                    enter(dependency)
                continue
            stack.pop()
            for lazy in dynamic:
                check(lazy)
            if not stack:
                return script
            preloads.append(script)

    entry = manifest[name(entry_key)]
    if not isinstance(entry, dict) or entry.get('isEntry') is not True:
        raise ValueError('Missing build entry')
    script = visit(entry_key)
    if not styles:
        raise ValueError('Missing build stylesheet')
    # Each file once, and never the entry's own module script, however many chunk names lead to it.
    preloads = [url for url in dict.fromkeys(preloads) if url != script]
    return {'script': script, 'styles': styles, 'preloads': preloads,
            'theme': asset('theme-init.js', SCRIPT_SUFFIXES), 'icon': asset('favicon.svg', ('.svg',))}


def _shell(template, **config):
    try:
        assets = _entry_assets(SHELL_ENTRIES[template])
    except (OSError, ValueError, KeyError):
        log_event('frontend_assets_unavailable', level=logging.ERROR, request_id=request_id())
        response = make_response(render_template(
            'error.html', status=503, title='Application unavailable',
            detail='The dashboard could not load. Try again later or use the legacy dashboard.',
            request_id=request_id(),
        ), 503)
    else:
        response = make_response(render_template(template, assets=assets, app_version=APP_VERSION, app_config={
            'app_base': url_for('frontend.overview'),
            'api_base': url_for('api.metadata').rsplit('/', 1)[0] + '/',
            'execution_base': url_for('execution', execution_id=0).rsplit('/', 1)[0] + '/',
            **config,
        }))
        response.headers['Content-Security-Policy'] = NATIVE_CSP
    response.headers['Cache-Control'] = 'no-store'
    return response


@blueprint.get('/', merge_slashes=False)
def overview():
    return _shell('app/index.html')


@blueprint.get('/executions/<execution_id>', merge_slashes=False)
def execution(execution_id):
    identifier(execution_id)
    return _shell('app/execution.html', execution_id=execution_id)


@blueprint.get('/history', merge_slashes=False)
def history():
    return _shell('app/history.html')


def _asset_cache_headers(response):
    filename = (request.view_args or {}).get('filename', '')
    if (request.endpoint == 'static' and response.status_code in (200, 206, 304)
            and filename.startswith('app/assets/') and '..' not in PurePosixPath(filename).parts):
        response.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
    return response


def register_frontend(app):
    app.register_blueprint(blueprint)
    app.after_request(_asset_cache_headers)
