"""
This script runs the ssis-dashboard-next application using a development server, on 127.0.0.1:5000 unless
SERVER_HOST or SERVER_PORT says otherwise. It is the only entry point that serves live updates.
"""

import atexit
from os import environ

from flask.cli import load_dotenv
from flask.helpers import get_debug_flag, get_load_dotenv

from dashboard import create_app
from dashboard.detector import start_for_process
from dashboard.stream import StreamingRequestHandler, enable_stream

# As `flask run` does: with python-dotenv installed, .env and .flaskenv can set DASHBOARD_CONFIG, FLASK_DEBUG and the
# server address before the app is created; variables already set are kept, and FLASK_SKIP_DOTENV turns this off.
if get_load_dotenv():
    load_dotenv()

app = create_app()


def serve(app, env=environ, run=None, register_exit=atexit.register):
    """Start the optional change detector and the development server with one debug decision.

    Resolve debug once, as app.run would (FLASK_DEBUG overrides the config), and pass it explicitly so
    the detector guard and the reloader agree: the reloader's watcher process never starts a detector.
    """
    host = env.get('SERVER_HOST', '127.0.0.1')
    try:
        port = int(env.get('SERVER_PORT', '5000'))
    except ValueError:
        port = 5000
    debug = get_debug_flag() if 'FLASK_DEBUG' in env else app.debug
    # The change stream is served only from this development entry point, whose request handler owns its
    # write path (progress deadline, teardown); other requests are handled as before.
    options = {'request_handler': StreamingRequestHandler} if enable_stream(app) else {}
    detector = start_for_process(app, reloader=debug, environ=env)
    if detector is not None:
        register_exit(detector.stop)
    (run or app.run)(host, port, threaded=True, debug=debug, use_reloader=debug, **options)
    return detector


if __name__ == '__main__':
    serve(app)
