"""
This script runs the ssis-dashboard-next application using a development server, on 127.0.0.1:5000 unless
SERVER_HOST or SERVER_PORT says otherwise. SERVER_HOST must resolve only to loopback addresses. It is the only
entry point that serves live updates.
"""

import atexit
import ipaddress
from os import environ
import socket

from flask.cli import load_dotenv, show_server_banner
from flask.helpers import get_debug_flag, get_load_dotenv
from werkzeug.debug import DebuggedApplication
from werkzeug.serving import run_simple

from dashboard import create_app
from dashboard.detector import start_for_process
from dashboard.stream import StreamingRequestHandler, enable_stream

# As `flask run` does: with python-dotenv installed, .env and .flaskenv can set DASHBOARD_CONFIG, FLASK_DEBUG and the
# server address before the app is created; variables already set are kept, and FLASK_SKIP_DOTENV turns this off.
if get_load_dotenv():
    load_dotenv()

app = create_app()
# The SERVER_HOST name the watcher checked, handed to the reloader's serving child with the socket it bound.
CHECKED_HOST = 'SSIS_DASHBOARD_CHECKED_HOST'


def loopback_host(host, port, resolve=None):
    """Return the numeric loopback address to bind for host; stop with the reason unless every address it resolves
    to is loopback.

    The development server has no authentication, so it listens on this machine only (R-11 of the 12 December
    review): a wildcard, another interface or a name that resolves anywhere else is refused before anything starts.
    The checked address is what gets bound: Werkzeug would otherwise resolve a name again, and pick IPv4 for it.
    IPv4 is preferred when a name has both, as Werkzeug does.
    """
    refused = (f'SERVER_HOST={host!r} is not a loopback address. The development server listens on this machine '
               'only: use 127.0.0.1, ::1 or localhost (or unset SERVER_HOST, including in .env or .flaskenv).')
    if not host:
        raise SystemExit(refused)
    try:
        # An IPv6 answer carries its scope separately (address, port, flow, scope): keep it with the address.
        answers = [(info[0], f'{info[4][0]}%{info[4][3]}' if len(info[4]) > 3 and info[4][3] and '%' not in info[4][0]
                    else info[4][0]) for info in (resolve or socket.getaddrinfo)(host, port, type=socket.SOCK_STREAM)]
    except (OSError, UnicodeError):
        raise SystemExit(refused) from None
    if not answers or not all(ipaddress.ip_address(address).is_loopback for _, address in answers):
        raise SystemExit(refused)
    # An IPv4-mapped loopback is bound as the IPv4 address it names.
    mapped = [str(getattr(ipaddress.ip_address(address), 'ipv4_mapped', None) or address) for _, address in answers]
    return min(mapped, key=lambda address: ':' in address)


def inherited_host(fd):
    """The address of the socket the reloader's watcher bound and handed to its serving child, which must be a
    listening TCP socket on loopback. The child reads it instead of resolving the name again; the socket stays open
    for Werkzeug."""
    unusable = 'The reloader passed no usable server socket (WERKZEUG_SERVER_FD).'
    try:
        sock = socket.socket(fileno=int(fd))
    except (TypeError, ValueError, OverflowError, OSError):
        raise SystemExit(unusable) from None
    try:
        if (sock.family not in (socket.AF_INET, socket.AF_INET6) or sock.type != socket.SOCK_STREAM
                or not sock.getsockopt(socket.SOL_SOCKET, socket.SO_ACCEPTCONN)):
            raise SystemExit(unusable)
        address = sock.getsockname()[0]
    except OSError:
        raise SystemExit(unusable) from None
    finally:
        sock.detach()
    if not ipaddress.ip_address(address).is_loopback:
        raise SystemExit(f'The inherited server socket listens on {address}, not a loopback address.')
    return address


def run_app(app, host, port, *, debug, alias, **options):
    """What app.run does for this launcher, without its second dotenv read: FLASK_SKIP_DOTENV=0 would make
    app.run read .env and .flaskenv again after the check, whatever load_dotenv says.

    The debugger is set up as run_simple would, trusting the bound address and also the SERVER_HOST name that was
    checked (alias), which run_simple would otherwise not know."""
    app.debug = debug
    show_server_banner(debug, app.name)
    application = app
    if debug:
        application = DebuggedApplication(app, evalex=True)
        for name in (host, alias):
            if name not in application.trusted_hosts:
                application.trusted_hosts.append(name)
    try:
        run_simple(host, port, application, use_debugger=False, **options)
    finally:
        app._got_first_request = False


def serve(app, env=environ, run=None, register_exit=atexit.register):
    """Start the optional change detector and the development server with one debug decision.

    Resolve debug once, as app.run would (FLASK_DEBUG overrides the config), and pass it explicitly so
    the detector guard and the reloader agree: the reloader's watcher process never starts a detector.
    """
    # As app.run does, a call from the flask CLI (flask shell, an imported module) starts no server.
    if env.get('FLASK_RUN_FROM_CLI') == 'true':
        return None
    host = alias = env.get('SERVER_HOST', '127.0.0.1')
    try:
        port = int(env.get('SERVER_PORT', '5000'))
    except ValueError:
        port = 5000
    # Checked before the stream, the detector or the server starts; the numeric address checked is the one bound.
    # Werkzeug serves the inherited socket exactly when WERKZEUG_RUN_MAIN is 'true' (the reloader's child).
    running_main = env.get('WERKZEUG_RUN_MAIN') == 'true'
    if running_main:
        # The child trusts only what the watcher checked: a SERVER_HOST that a reload's .env adds is not it.
        host = inherited_host(env.get('WERKZEUG_SERVER_FD'))
        alias = env.get(CHECKED_HOST, host)
    else:
        host = loopback_host(host, port)
        env[CHECKED_HOST] = alias
    debug = get_debug_flag() if 'FLASK_DEBUG' in env else app.debug
    # The change stream is served only from this development entry point, whose request handler owns its
    # write path (progress deadline, teardown); other requests are handled as before.
    options = {'request_handler': StreamingRequestHandler} if enable_stream(app) else {}
    detector = start_for_process(app, reloader=debug, environ=env)
    if detector is not None:
        register_exit(detector.stop)
    # The dotenv files were read above; run_app does not read them again, so nothing changes what was checked.
    (run or (lambda *args, **kwargs: run_app(app, *args, **kwargs)))(
        host, port, threaded=True, debug=debug, use_reloader=debug, alias=alias, **options)
    return detector


if __name__ == '__main__':
    serve(app)
