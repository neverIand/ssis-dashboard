"""Stream latency run: ordinary API latency with and without open change streams, on this PC's development server
against the SSISDB in your configuration. It decides budget 18 (P5.3f; docs/API_ACCEPTANCE.md, "Stream latency run").

What it does (about 20-45 minutes; read-only SQL, no package runs):
1. starts its own development server on a loopback port: runserver.py's application, stream request handler and
   change detector, with detection and the stream on and the budgets' settings (5 s polls, four streams);
2. picks three ordinary reads: the Overview execution page (limit 50) and its summary over a window that ends when
   the run starts (the last 30 days, or the configured maximum range if shorter; --days sets it, up to that range), and
   History (limit 50) for the most frequent package, among the window's newest 200 executions, whose History has rows;
3. runs 12 order-balanced quartets of blocks (no streams, four, four, none) of 50 serial rounds over the three reads;
   a separate reader process holds the four streams, as browser tabs hold them;
4. pairs every read with the server's own duration and SQL time, and writes report.md and report.json.

Budget 18, fixed before any run: met when, for each read, the p95 with four streams is at most 1.10 x the p95 without,
and the execution page's p95 stays under 1 s (the page target). The run stops as invalid on a failed read or one over
120 s, a stream that does not open with `resync` or that the server closed before the block's last read, or a
connection count it cannot account for. Only the default design counts as a decision run.

Usage (repository root, in the dashboard's Python environment; close other dashboard pages first):
    python -B tools/stream_latency.py --config path/to/dashboard.cfg [--out NEW_DIR] [--port 5580] [--days DAYS]
The saved files name no folder, project or package and hold no configuration path or connection details; errors
are shown on the console only.
"""
import argparse
import datetime as dt
import http.client
import json
import math
import os
import platform
import queue
import secrets
import signal
import socket
import subprocess
import sys
import threading
import time
import traceback
import urllib.parse
from collections import Counter, deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STREAMS = 4                         # the stream cap (budget 9), held open in the four-stream blocks
LIMIT = 1.10                        # budget 18: the p95 with streams at most 10 % above the p95 without
PAGE_TARGET_MS = 1000               # and the execution page's p95 under 1 s, which still applies (the roadmap)
DESIGN = {'quartets': 12, 'rounds': 50}
DEFAULT_DAYS = 30                   # the window without --days, shortened to the configured maximum range
READS = ('executions', 'summary', 'history')
READ_LIMIT = 120                    # seconds from a read's start; a watchdog cuts it off there
SETTLE = 15                         # seconds to reach a block's connection count
TOKEN_HEADER = 'X-Stream-Latency-Run'
TOKEN_ENV = 'STREAM_LATENCY_TOKEN'
# The budgets' settings, whatever the configuration says; streams outlive any block, so none ends inside one.
SERVER_SETTINGS = {'CHANGE_DETECTION_ENABLED': True, 'CHANGE_DETECTION_INTERVAL_SECONDS': 5,
                   'CHANGE_STREAM_ENABLED': True, 'CHANGE_STREAM_MAX_STREAMS': STREAMS,
                   'CHANGE_STREAM_HEARTBEAT_SECONDS': 15, 'CHANGE_STREAM_LIFETIME_SECONDS': 3600,
                   'TRUSTED_HOSTS': ['127.0.0.1'], 'LOG_LEVEL': 'INFO', 'DEBUG': False}
# The server log keeps only these fields, in the order the server wrote the events.
LOGGED = {'request_completed': ('request_id', 'endpoint', 'status', 'duration_ms', 'query_count', 'query_duration_ms'),
          'change_stream_closed': ('request_id', 'outcome')}


class Invalid(Exception):
    """The run cannot decide budget 18; the reason is safe to show and save."""


STOP_REQUESTED = False
# Children run in their own process group, so a Ctrl+C in the console reaches only this process, which stops them.
CHILD_FLAGS = getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0)


def on_interrupt(*_):
    """Ctrl+C only records the request: one assignment, with no output and no lock, so it cannot raise or block
    wherever it lands. The run stops at its next check, between measuring steps, and still cleans up and reports."""
    global STOP_REQUESTED
    STOP_REQUESTED = True


def say(*parts, error=False):
    """Console output is best effort: a closed or broken console must not stop the run, skip its cleanup or fail
    the exit status. A stream that fails once becomes None, so later output and the flush at exit skip it."""
    name = 'stderr' if error else 'stdout'
    if getattr(sys, name) is None:                      # print(file=None) would fall back to stdout
        return
    try:
        print(*parts, file=getattr(sys, name), flush=True)
    except Exception:                                   # noqa: BLE001 - diagnostics only
        setattr(sys, name, None)


def say_traceback():
    if sys.stderr is None:
        return
    try:
        traceback.print_exc()
    except Exception:                                   # noqa: BLE001 - diagnostics only
        sys.stderr = None


def check_interrupt():
    if STOP_REQUESTED:
        say('Ctrl+C: stopping, then cleaning up...', error=True)
        raise Invalid('interrupted')


# --- the server (`serve`) ------------------------------------------------------------------------------------------
def serve(args):
    """runserver.py's development server, bound to loopback, saving only allowed fields of completed requests and
    closed streams, in order."""
    import logging
    sys.path.insert(0, str(ROOT))
    from dashboard import create_app
    from dashboard.detector import start_for_process
    from dashboard.stream import StreamingRequestHandler, enable_stream

    class Events(logging.Handler):
        def __init__(self, path):
            super().__init__()
            self.file = open(path, 'a', encoding='utf-8')

        def emit(self, record):
            event = getattr(record, 'dashboard_event', None)
            if isinstance(event, dict) and event.get('event') in LOGGED:
                fields = LOGGED[event['event']]
                self.file.write(json.dumps({'event': event['event'], **{k: event.get(k) for k in fields}}) + '\n')
                self.file.flush()

    app = create_app(dict(SERVER_SETTINGS), config_path=os.path.abspath(args.config))
    app.logger.addHandler(Events(args.log))
    app.logger.setLevel(logging.INFO)
    logging.getLogger('werkzeug').setLevel(logging.ERROR)   # its access lines carry the History read's names
    token = os.environ.get(TOKEN_ENV, '')

    @app.after_request
    def mark(response):
        response.headers[TOKEN_HEADER] = token          # tells the run that this process answered
        return response

    if not enable_stream(app):
        raise SystemExit('the change stream could not be enabled')
    start_for_process(app, reloader=False)
    app.run('127.0.0.1', args.port, threaded=True, debug=False, use_reloader=False,
            request_handler=StreamingRequestHandler)


# --- the stream readers (`readers`) --------------------------------------------------------------------------------
class Reader(threading.Thread):
    """One change stream, read (chunk-decoded) until it ends or is closed; its status, first event and request ID."""

    def __init__(self, port, token):
        super().__init__(daemon=True)
        self.port, self.token, self.opened = port, token, threading.Event()
        self.status = self.first = self.sock = self.request_id = None

    def run(self):
        try:
            connection = http.client.HTTPConnection('127.0.0.1', self.port, timeout=None)
            connection.request('GET', '/api/v1/changes', headers={'Accept': 'text/event-stream'})
            self.sock = connection.sock         # http.client drops it once a response says Connection: close
            response = connection.getresponse()
            ours = response.getheader(TOKEN_HEADER) == self.token
            self.status = response.status if ours else 'foreign'
            self.request_id = response.getheader('X-Request-ID') if ours else None
            if response.status == 200 and ours:
                while line := response.readline():
                    if line.startswith(b'event:') and self.first is None:
                        self.first = line[6:].strip().decode('ascii', 'replace')
                        self.opened.set()
        except (OSError, http.client.HTTPException):
            pass
        finally:
            self.opened.set()

    def close(self):
        if self.sock is not None:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)    # first: the response's file still holds the socket
                self.sock.close()
            except OSError:
                pass


def readers(args):
    """Open N streams; print `open <status>:<first event>:<request ID> ...`; hold them until a line on stdin, then
    close them, print `closed` and exit."""
    token = os.environ.get(TOKEN_ENV, '')
    held = [Reader(args.port, token) for _ in range(args.count)]
    for reader in held:
        reader.start()
    for reader in held:
        reader.opened.wait(30)
    print('open', ' '.join(f'{r.status}:{r.first}:{r.request_id}' for r in held), flush=True)
    sys.stdin.readline()
    for reader in held:
        reader.close()
    for reader in held:
        reader.join(5)
    print('closed', flush=True)


# --- helpers -------------------------------------------------------------------------------------------------------
def get(port, path, limit=None):
    """One GET on its own connection straight to the loopback port (no proxy, no redirect followed), cut off by a
    watchdog `limit` seconds (READ_LIMIT by default) after it began: (ms, status, body, headers). Raises OSError or
    HTTPException."""
    limit = READ_LIMIT if limit is None else limit
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=limit)
    sockets, fired = [], threading.Event()

    def abort():
        fired.set()
        for sock in sockets:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    watchdog = threading.Timer(limit, abort)
    began = time.perf_counter()
    watchdog.start()
    try:
        connection.request('GET', path, headers={'Accept': 'application/json'})
        sockets.append(connection.sock)     # kept here: http.client drops it once an answer says Connection: close
        if fired.is_set():
            abort()
        response = connection.getresponse()
        body = response.read()
        return (time.perf_counter() - began) * 1000, response.status, body, response.headers
    finally:
        watchdog.cancel()
        connection.close()


def rows_in(body):
    """The number of rows in a list answer, or None."""
    try:
        data = json.loads(body).get('data')
    except (ValueError, AttributeError):
        return None
    return len(data) if isinstance(data, list) else None


def measure(port, path, token):
    """(ms, status, bytes, request ID, rows). The status is not 200 for a failure, an answer without the run's header
    (any status) or a read over the limit; rows are counted after the timing."""
    began = time.perf_counter()
    try:
        ms, status, body, headers = get(port, path)
    except (OSError, http.client.HTTPException):
        over = time.perf_counter() - began >= READ_LIMIT
        return None, f'over {READ_LIMIT} s' if over else 'no answer', 0, None, None
    if headers.get(TOKEN_HEADER) != token:
        return ms, 'foreign', len(body), None, None
    if ms > READ_LIMIT * 1000:
        return ms, f'over {READ_LIMIT} s', len(body), headers.get('X-Request-ID'), None
    return ms, status, len(body), headers.get('X-Request-ID'), rows_in(body)


def percentile(values, q):
    """Nearest rank."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(q * len(ordered)) - 1)] if ordered else None


def count_established(netstat_output, port):
    """Client connections to 127.0.0.1:port in `netstat -ano -p TCP` output (Windows)."""
    return sum(1 for fields in map(str.split, netstat_output.splitlines())
               if len(fields) >= 4 and fields[3] == 'ESTABLISHED' and fields[2] == f'127.0.0.1:{port}')


def established(port, timeout=10):
    """Client connections to the test port, or None when netstat cannot tell in time."""
    try:
        result = subprocess.run(['netstat', '-ano', '-p', 'TCP'], capture_output=True, text=True,
                                timeout=max(0.1, timeout))
    except (OSError, subprocess.SubprocessError):
        return None
    return count_established(result.stdout, port) if result.returncode == 0 else None


def settle(port, expected, block):
    """Wait, at most SETTLE seconds in all (monotonic), for exactly `expected` client connections to the test port;
    a count that netstat reports after the deadline does not count."""
    deadline, count = time.monotonic() + SETTLE, None
    while (remaining := deadline - time.monotonic()) > 0:
        check_interrupt()
        count = established(port, timeout=remaining)
        if count == expected and time.monotonic() <= deadline:
            return
        time.sleep(min(1, max(0, deadline - time.monotonic())))
    raise Invalid(f'block {block}: {count} client connections to the test port within {SETTLE} s, {expected} '
                  'expected (None: netstat could not tell); close other pages and run again')


def block_order(quartets):
    """Order-balanced blocks: each quartet runs no streams, four, four, none."""
    return [0, STREAMS, STREAMS, 0] * quartets


def candidates(rows):
    """(folder, project, package) by number of executions among the rows, most first."""
    return [key for key, _ in Counter((r['folder_name'], r['project_name'], r['package_name'])
                                      for r in rows).most_common()]


def read_log(path):
    """The server's saved events, in the order it wrote them."""
    records = []
    if Path(path).exists():
        for line in Path(path).read_text(encoding='utf-8').splitlines():
            try:
                records.append(json.loads(line))
            except ValueError:
                continue
    return records


def stream_problems(records, last_read, streams):
    """Streams (request IDs) the server did not close after the request line of `last_read` (the block's marker
    read): closed before it, or not closed yet. Order in the server's log decides, not clocks."""
    index = {}
    for position, record in enumerate(records):
        if record.get('event') in ('request_completed', 'change_stream_closed'):
            index.setdefault((record['event'], record.get('request_id')), position)
    last = index.get(('request_completed', last_read))
    if last is None:
        return ['the marker read is not in the server log']
    problems = []
    for stream in streams:
        closed = index.get(('change_stream_closed', stream))
        if closed is None:
            problems.append(f'stream {str(stream)[:8]} has no close in the server log')
        elif closed < last:
            problems.append(f'stream {str(stream)[:8]} closed before the block ended')
    return problems


class Lines:
    """A child's output lines, read on a thread, so a wait for one has a deadline."""

    def __init__(self, stream, keep=0):
        self.queue, self.tail = queue.Queue(), deque(maxlen=keep) if keep else None
        threading.Thread(target=self._pump, args=(stream,), daemon=True).start()

    def _pump(self, stream):
        for line in stream:
            if self.tail is not None:
                self.tail.append(line.rstrip())
            else:
                self.queue.put(line)
        self.queue.put(None)

    def next(self, timeout):
        try:
            return self.queue.get(timeout=timeout)
        except queue.Empty:
            return None


HOLDERS = []


class StreamHolder:
    """A separate reader process, listed in HOLDERS before its process starts so that cleanup finds it."""

    def __init__(self):
        self.process = self.lines = None
        self.opened = []
        HOLDERS.append(self)

    def start(self, port, count, token):
        self.process = subprocess.Popen([sys.executable, '-B', str(Path(__file__).resolve()), 'readers', '--port',
                                         str(port), '--count', str(count)], stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, text=True, env={**os.environ, TOKEN_ENV: token},
                                        creationflags=CHILD_FLAGS)
        self.lines = Lines(self.process.stdout)
        return self

    def wait_open(self):
        """[(status, first event, request ID)] for each stream."""
        line = (self.lines.next(60) or '').split()
        self.opened = [tuple(item.split(':', 2)) for item in line[1:]] if line[:1] == ['open'] else []
        return self.opened

    def close(self):
        if self.process is None:
            return
        try:
            if self.process.poll() is None:
                self.process.stdin.write('\n')
                self.process.stdin.flush()
                self.lines.next(20)
        except OSError:
            pass
        finally:
            stop(self.process)

    def alive(self):
        return self.process is not None and self.process.poll() is None


def stop(process, wait=15):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(wait)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(wait)


def port_free(port, wait=10):
    """True once a connection to the port is refused; a timeout tells nothing. Windows refuses after about 2 s."""
    deadline = time.monotonic() + wait
    while True:
        try:
            socket.create_connection(('127.0.0.1', port), timeout=3).close()
        except ConnectionRefusedError:
            return True
        except OSError:
            pass
        if time.monotonic() >= deadline:
            return False
        time.sleep(1)


# --- the run -------------------------------------------------------------------------------------------------------
def wait_ready(port, server, token, server_output, timeout=120):
    """Until this run's server answers /meta with the stream on, and a stream opens with `resync` (a healthy detector)."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        check_interrupt()
        if server.poll() is not None:
            say('\n'.join(server_output.tail), error=True)
            raise Invalid('the test server stopped during startup (its output is shown above, and not saved)')
        try:
            _, status, body, headers = get(port, '/api/v1/meta', limit=5)
            meta = json.loads(body)['data']
            if status == 200 and headers.get(TOKEN_HEADER) == token and meta['capabilities'].get('change_stream'):
                probe = StreamHolder()
                try:
                    opened = probe.start(port, 1, token).wait_open()
                finally:
                    probe.close()
                if [item[:2] for item in opened] == [('200', 'resync')]:
                    return meta
        except (OSError, http.client.HTTPException, ValueError, KeyError):
            pass
        time.sleep(3)
    raise Invalid('the test server did not become ready: no healthy change detector within 2 minutes')


def window_hours(days, max_hours):
    """The run's window in hours. Without --days: DEFAULT_DAYS, or the configured maximum range if that is shorter.
    With it: exactly that many days, which must fit the maximum range, so a run never measures a shorter window than
    the one asked for."""
    if days is None:
        return min(DEFAULT_DAYS * 24, max_hours)
    if days * 24 > max_hours:
        raise Invalid(f'--days {days} is longer than the configured maximum range of {max_hours} hours '
                      f'({max_hours / 24:g} days); raise API_MAX_RANGE_HOURS in the configuration or choose fewer days')
    return days * 24


def choose_reads(port, token, hours):
    """The three reads over a window fixed for the run; History for the most frequent package with History rows."""
    def read(path, what):
        check_interrupt()
        try:
            ms, status, body, headers = get(port, path)
        except (OSError, http.client.HTTPException) as error:
            raise Invalid(f'choosing the reads: the {what} read failed ({type(error).__name__})') from None
        if status != 200 or headers.get(TOKEN_HEADER) != token or ms > READ_LIMIT * 1000:
            raise Invalid(f'choosing the reads: the {what} read failed ({status})')
        return json.loads(body)

    end = dt.datetime.now(dt.timezone.utc).replace(second=0, microsecond=0)
    try:
        start = end - dt.timedelta(hours=hours)
    except OverflowError:
        raise Invalid(f'a window of {hours} hours reaches before year 1; choose fewer --days') from None
    window = {'from': start.strftime('%Y-%m-%dT%H:%M:%SZ'), 'to': end.strftime('%Y-%m-%dT%H:%M:%SZ')}
    rows = read('/api/v1/executions?' + urllib.parse.urlencode({**window, 'limit': 200}), 'execution')['data']
    history = None
    for folder, project, package in candidates(rows):
        path = '/api/v1/history?' + urllib.parse.urlencode({'match': 'exact', 'folder': folder, 'project': project,
                                                             'package': package, 'limit': 50})
        if read(path, 'History')['data']:
            history = path
            break
    if history is None:
        raise Invalid(f'no package with running or succeeded executions in History among the last {hours} hours; '
                      'try another --days')
    paths = {'executions': '/api/v1/executions?' + urllib.parse.urlencode({**window, 'limit': 50}),
             'summary': '/api/v1/metrics/summary?' + urllib.parse.urlencode(window), 'history': history}
    shape = {}
    for case, path in paths.items():
        data = read(path, case).get('data')
        shape[case] = {'rows': len(data) if isinstance(data, list) else None}
    return paths, {'hours': hours, 'window': window, 'executions_sampled': len(rows), 'reads': shape}


def analyse(observations, blocks, records, expected):
    """Per read and stream count: client percentiles, server and SQL p95, outside-server p95 and halves; the problems
    that make a run invalid (a read not answered and paired, or not the expected count); each read's ratio test on
    unrounded p95s; and the execution page's target."""
    server = {r['request_id']: r for r in records if r.get('event') == 'request_completed' and r.get('request_id')}
    for o in observations:
        line = server.get(o['request_id'])
        o['server_ms'] = line['duration_ms'] if line else None
        o['sql_ms'] = line['query_duration_ms'] if line else None
    result = {'observations': len(observations), 'limit': LIMIT, 'page_target_ms': PAGE_TARGET_MS, 'reads': {},
              'problems': []}
    show = lambda v: round(v, 1) if v is not None else None     # noqa: E731 - display only
    for case in READS:
        per, raw = {}, {}
        for streams in (0, STREAMS):
            rows = [o for o in observations if o['case'] == case and o['streams'] == streams]
            good = [o for o in rows if o['status'] == 200 and o['ms'] is not None and o['server_ms'] is not None]
            if len(good) != expected or len(rows) != expected:
                result['problems'].append(f'{case} with {streams} streams: {len(good)} answered and paired of '
                                          f'{expected} expected')
            ms = [o['ms'] for o in good]
            raw[streams] = percentile(ms, 0.95)
            per[streams] = {
                'n': len(good),
                **{name: show(percentile(ms, q)) for name, q in (('median', 0.5), ('p75', 0.75), ('p90', 0.9),
                                                                 ('p95', 0.95), ('p99', 0.99))},
                'max': show(max(ms)) if ms else None,
                'server_p95': show(percentile([o['server_ms'] for o in good], 0.95)),
                'sql_p95': show(percentile([o['sql_ms'] for o in good], 0.95)),
                'outside_server_p95': show(percentile([o['ms'] - o['server_ms'] for o in good], 0.95)),
                'half_p95': [show(percentile([o['ms'] for o in good if (o['block'] < blocks / 2) == first], 0.95))
                             for first in (True, False)],
            }
        ratio = raw[STREAMS] / raw[0] if raw[0] and raw[STREAMS] else None
        result['reads'][case] = {
            'no_streams': per[0], 'four_streams': per[STREAMS],
            'p95_ratio': round(ratio, 3) if ratio is not None else None,
            'within_limit': ratio is not None and ratio <= LIMIT,
            'server_p95_ratio': round(per[STREAMS]['server_p95'] / per[0]['server_p95'], 3)
            if per[0]['server_p95'] and per[STREAMS]['server_p95'] else None,
            'half_ratios': [round(per[STREAMS]['half_p95'][h] / per[0]['half_p95'][h], 3)
                            if per[0]['half_p95'][h] and per[STREAMS]['half_p95'][h] else None for h in (0, 1)],
        }
        if case == 'executions':
            result['page_target_met'] = all(v is not None and v < PAGE_TARGET_MS for v in raw.values())
            counts = sorted({o.get('rows') for o in observations if o['case'] == case and o['status'] == 200},
                            key=lambda v: -1 if v is None else v)
            result['page_rows'] = counts
            result['page_full'] = counts == [50]        # every timed execution-page read held 50 rows
    return result


def decide(report, environment):
    """The one verdict both reports give: ('met' | 'not met' | 'page target not exercised' | 'invalid' |
    'not a decision run', its sentence). Met needs the full 50-row execution page."""
    if environment.get('stopped'):
        return 'invalid', f"**Invalid run**: {environment['stopped']}"
    if report['problems']:
        return 'invalid', '**Invalid run**: ' + '; '.join(report['problems'])
    if not environment['decision_run']:
        return 'not a decision run', ('Not a decision run: the figures only check the setup (budget 18 asks for each '
                                      f'p95 ratio at most {LIMIT} and the execution page p95 under 1 s).')
    met = all(r['within_limit'] for r in report['reads'].values()) and report.get('page_target_met', False)
    if not met:
        return 'not met', (f'**Budget 18 NOT met** (each p95 ratio at most {LIMIT}, and the execution page p95 under '
                           '1 s).')
    if not report.get('page_full'):
        return 'page target not exercised', (
            f"**Ratios and timings within budget 18, but not decided**: the timed execution-page reads returned "
            f"{report.get('page_rows')} rows, not 50 every time, so the full 50-row page target was not exercised. "
            'Run again with a longer --days (raising API_MAX_RANGE_HOURS in the configuration if it needs more '
            'than that range), so that the window holds at least 50 executions.')
    return 'met', f'**Budget 18 met** (each p95 ratio at most {LIMIT}, and the 50-row execution page p95 under 1 s).'



def markdown(report, environment):
    reads = (environment.get('reads') or {}).get('reads', {})
    lines = ['# Stream latency run (budget 18)', '',
             f"{environment['finished_utc']} · app {environment['app_version']} · revision {environment['revision']} · "
             f"Python {environment['python']} · {environment['platform']}", '',
             f"Design: {environment['design']['quartets']} quartets of {environment['design']['rounds']} rounds"
             f"{'' if environment['decision_run'] else ' (not the default design)'}. Server settings pinned: "
             f"{SERVER_SETTINGS['CHANGE_DETECTION_INTERVAL_SECONDS']} s polls, {STREAMS} streams.", '']
    chosen = environment.get('reads') or {}
    if chosen.get('window'):
        lines += [f"Window: {chosen['window']['from']} to {chosen['window']['to']} ({chosen['hours'] / 24:g} days), "
                  f"History's package chosen among its newest {chosen['executions_sampled']} executions.", '']
    lines += ['| Read | Rows | Median 0 / 4 streams | p95 0 / 4 streams | p95 ratio | Server p95 0 / 4 | Halves | Within |',
              '| --- | --- | --- | --- | --- | --- | --- | --- |']
    for case, r in report['reads'].items():
        a, b = r['no_streams'], r['four_streams']
        rows = reads.get(case, {}).get('rows')
        lines.append(f"| {case} | {'—' if rows is None else rows} | {a['median']} / {b['median']} ms | "
                     f"{a['p95']} / {b['p95']} ms | {r['p95_ratio']} | {a['server_p95']} / {b['server_p95']} ms | "
                     f"{r['half_ratios']} | {'yes' if r['within_limit'] else 'no'} |")
    lines += ['', decide(report, environment)[1], '',
              f"Execution page p95 under 1 s: {'yes' if report.get('page_target_met') else 'no'}; its timed reads "
              f"returned {report.get('page_rows')} rows, so the full 50-row page is "
              f"{'exercised' if report.get('page_full') else 'not exercised'}.", '']
    return '\n'.join(lines)


def run(args):
    signal.signal(signal.SIGINT, on_interrupt)
    out = Path(args.out).resolve() if args.out else \
        ROOT / '.local' / 'tmp' / f"stream-latency-{dt.datetime.now(dt.timezone.utc):%Y%m%dT%H%M%SZ}"
    if not port_free(args.port, wait=1):
        raise SystemExit(f'port {args.port} is already in use; choose another with --port')
    if established(args.port) is None:
        raise SystemExit('this run needs Windows netstat to check its connections')
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        out.mkdir()                                     # a new folder, claimed atomically
        open(out / '.active', 'x').close()
    except FileExistsError:
        raise SystemExit(f'{out} already exists; choose a new --out') from None
    token, log = secrets.token_hex(8), out / 'server.log'
    observations, notes, stopped, reads, completed = [], [], None, {}, False
    server = holder = None
    order = block_order(args.quartets)
    try:
        server = subprocess.Popen([sys.executable, '-B', str(Path(__file__).resolve()), 'serve',
                                   '--config', os.path.abspath(args.config), '--port', str(args.port),
                                   '--log', str(log)],
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=str(ROOT),
                                  env={**os.environ, TOKEN_ENV: token}, creationflags=CHILD_FLAGS)
        server_output = Lines(server.stdout, keep=40)       # shown on the console if it fails; never saved
        say('starting the test server and waiting for a healthy change detector...')
        meta = wait_ready(args.port, server, token, server_output)
        paths, reads = choose_reads(args.port, token, window_hours(args.days, meta['limits']['max_range_hours']))
        began = time.monotonic()
        for index, streams in enumerate(order):
            check_interrupt()
            settle(args.port, 0, index)
            note = {'block': index, 'streams': streams}
            if streams:
                holder = StreamHolder()
                opened = holder.start(args.port, streams, token).wait_open()
                note['opened'] = [item[:2] for item in opened]
                if note['opened'] != [('200', 'resync')] * streams:
                    raise Invalid(f'block {index}: streams opened as {note["opened"]}')
                settle(args.port, streams, index)
            for case, path in paths.items():
                for _ in range(2):
                    check_interrupt()
                    status = measure(args.port, path, token)[1]
                    if status != 200:
                        raise Invalid(f'block {index}: a warm-up {case} read failed ({status})')
            for round_ in range(args.rounds):
                for case, path in paths.items():
                    check_interrupt()
                    ms, status, size, request_id, rows = measure(args.port, path, token)
                    observations.append({'block': index, 'streams': streams, 'round': round_, 'case': case,
                                         'ms': ms, 'status': status, 'bytes': size, 'rows': rows,
                                         'request_id': request_id})
                    if status != 200:
                        raise Invalid(f'block {index}: a {case} read failed ({status})')
            if holder is not None:
                # The server logs a request before sending its body, so an untimed marker read, made once the last
                # timed read has fully arrived, is the point every stream must outlive. Then the streams close;
                # each close must come after the marker in the server's own log order.
                marker = measure(args.port, '/api/v1/meta', token)
                if marker[1] != 200:
                    raise Invalid(f'block {index}: the marker read failed ({marker[1]})')
                holder.close()
                holder = None
                last, ids = marker[3], [item[2] for item in opened]
                deadline = time.monotonic() + 10
                while (problems := stream_problems(read_log(log), last, ids)) and time.monotonic() < deadline:
                    time.sleep(0.5)
                if problems:
                    raise Invalid(f'block {index}: ' + '; '.join(problems))
            notes.append(note)
            time.sleep(3)
            done = index + 1
            left = (time.monotonic() - began) / done * (len(order) - done)
            say(f'block {done}/{len(order)} ({streams} streams) done; about {left / 60:.0f} min left')
            (out / 'run.json').write_text(json.dumps({'blocks': notes, 'observations': observations}), encoding='utf-8')
        completed = True
    except Invalid as error:
        stopped = str(error)
    except Exception as error:          # noqa: BLE001 - the details go to the console only
        stopped = f'an unexpected {type(error).__name__} (details on the console, not saved)'
        say_traceback()
    finally:                            # the cleanup and both reports, on every way out
        if not completed and stopped is None:
            stopped = 'stopped before the measurements finished'
        finish(args, out, log, server, observations, notes, stopped, reads, order)


def finish(args, out, log, server, observations, notes, stopped, reads, order):
    """Stop every child, check the port, and write both reports; `.active` goes only when nothing is left."""
    for step in [h.close for h in HOLDERS if h.alive()] + ([lambda: stop(server)] if server is not None else []):
        try:
            step()
        except Exception:                               # noqa: BLE001 - every cleanup step runs
            say_traceback()
    gone = not any(h.alive() for h in HOLDERS) and (server is None or server.poll() is not None)
    released = gone and port_free(args.port)
    # `stopped` is settled in run(): the reports describe the measurements, and a Ctrl+C after the last measuring
    # step changes none of them, nor the cleanup, so it does not mark the run.
    sys.path.insert(0, str(ROOT))
    from dashboard.version import APP_VERSION
    try:
        revision = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True,
                                  cwd=str(ROOT), timeout=10).stdout.strip() or 'unknown'
    except (OSError, subprocess.SubprocessError):
        revision = 'unknown'
    environment = {'finished_utc': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),
                   'app_version': APP_VERSION, 'revision': revision, 'python': platform.python_version(),
                   'platform': platform.platform(), 'cpus': os.cpu_count(),
                   'design': {'quartets': args.quartets, 'rounds': args.rounds},
                   'decision_run': args.quartets == DESIGN['quartets'] and args.rounds == DESIGN['rounds'],
                   'server_settings': {k: v for k, v in SERVER_SETTINGS.items() if k.startswith('CHANGE_')},
                   'reads': reads, 'stopped': stopped}
    report = analyse(observations, len(order), read_log(log), args.quartets * 2 * args.rounds)
    report['verdict'] = decide(report, environment)[0]
    (out / 'run.json').write_text(json.dumps({'blocks': notes, 'observations': observations}), encoding='utf-8')
    (out / 'report.json').write_text(json.dumps({'environment': environment, 'report': report}, indent=1),
                                     encoding='utf-8')
    (out / 'report.md').write_text(markdown(report, environment), encoding='utf-8')
    if released:
        (out / '.active').unlink(missing_ok=True)
    say(markdown(report, environment))
    if not released:
        say(f'A child process or the test port {args.port} is still alive; .active is kept.')
    if STOP_REQUESTED and not stopped:
        say('Ctrl+C was pressed, but the measurements finished before the run acted on it, so the reports stand.')
    say(f'Output: {out}')


def day_count(value):
    days = int(value)
    if days < 1:
        raise argparse.ArgumentTypeError('choose at least 1 day')
    return days


def port_number(value):
    port = int(value)
    if not 1024 <= port <= 65535:
        raise argparse.ArgumentTypeError('choose a port from 1024 to 65535')
    return port


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--config', help='the dashboard configuration file (with the SSISDB connection)')
    parser.add_argument('--out', default=None, help='a new output folder (default .local/tmp/stream-latency-<UTC>)')
    parser.add_argument('--port', type=port_number, default=5580, help='a free loopback port for the test server')
    parser.add_argument('--days', type=day_count, default=None, metavar='DAYS',
                        help=f'the window of the execution page and summary, ending when the run starts: the last '
                             f'{DEFAULT_DAYS} days by default, or the configured maximum range if shorter; at most '
                             'API_MAX_RANGE_HOURS / 24 days (31 by default), so raise that for a longer window')
    parser.add_argument('--quartets', type=int, default=DESIGN['quartets'], help=argparse.SUPPRESS)
    parser.add_argument('--rounds', type=int, default=DESIGN['rounds'], help=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest='mode')            # the two helper modes the run starts itself
    s = sub.add_parser('serve')
    s.add_argument('--config', required=True)
    s.add_argument('--port', type=port_number, required=True)
    s.add_argument('--log', required=True)
    r = sub.add_parser('readers')
    r.add_argument('--port', type=port_number, required=True)
    r.add_argument('--count', type=int, required=True)
    args = parser.parse_args(argv)
    if args.mode == 'serve':
        serve(args)
    elif args.mode == 'readers':
        readers(args)
    elif not args.config:
        parser.error('--config is required')
    else:
        run(args)


if __name__ == '__main__':
    main()
