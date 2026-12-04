"""tools/stream_latency.py (budget 18): block order, package choice, netstat parsing, the server log's order, validity
and the one verdict with the page target, reads over the limit or from another process, a stream ended by its last
chunk, a late connection count, holding back Ctrl+C, the window, and stopping a child."""
import argparse
import http.server
import importlib.util
import io
import json
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from email.message import Message
from pathlib import Path
from unittest import mock

_PATH = Path(__file__).resolve().parents[1] / 'tools' / 'stream_latency.py'
_SPEC = importlib.util.spec_from_file_location('stream_latency', _PATH)
tool = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(tool)


def observations(case, streams, values, block=0, status=200, rows=50):
    return [{'block': block, 'streams': streams, 'round': i, 'case': case, 'ms': v, 'status': status, 'bytes': 1,
             'rows': rows if case != 'summary' else None, 'request_id': f'{case}-{streams}-{block}-{i}'}
            for i, v in enumerate(values)]


def paired(obs, skip=()):
    """The server log records for the observations (every one paired except `skip`)."""
    return [{'event': 'request_completed', 'request_id': o['request_id'], 'duration_ms': (o['ms'] or 0) - 1,
             'query_duration_ms': (o['ms'] or 0) - 2} for o in obs if o['request_id'] not in skip]


def environment(**changes):
    return {'finished_utc': 'now', 'app_version': 'x', 'revision': 'r', 'python': '3', 'platform': 'p',
            'design': {'quartets': 12, 'rounds': 50}, 'decision_run': True, 'stopped': None,
            'reads': {'reads': {case: {'rows': None} for case in tool.READS}}, **changes}


def even(values_with, values_without=None, rows=50):
    obs = []
    for case in tool.READS:
        obs += observations(case, 0, values_without or [10.0] * 20, rows=rows) +             observations(case, 4, values_with, 1, rows=rows)
    return obs


def headers(**values):
    message = Message()
    for key, value in values.items():
        message[key] = value
    return message


class StreamLatencyTest(unittest.TestCase):
    def test_blocks_are_order_balanced(self):
        order = tool.block_order(12)
        self.assertEqual(order[:4], [0, 4, 4, 0])
        self.assertEqual((len(order), order.count(0)), (48, 24))

    def test_every_package_is_a_candidate_by_frequency(self):
        rows = [{'folder_name': 'F', 'project_name': 'P', 'package_name': f'p{i}'} for i in range(12)] + \
               [{'folder_name': 'F', 'project_name': 'P', 'package_name': 'p11'}]
        found = tool.candidates(rows)
        self.assertEqual((len(found), found[0]), (12, ('F', 'P', 'p11')))

    def test_netstat_counts_only_client_connections_to_the_test_endpoint(self):
        output = '\n'.join([
            '  TCP    127.0.0.1:5580         0.0.0.0:0              LISTENING       10',
            '  TCP    127.0.0.1:5580         127.0.0.1:60001        ESTABLISHED     10',
            '  TCP    127.0.0.1:60001        127.0.0.1:5580         ESTABLISHED     11',
            '  TCP    127.0.0.1:60002        127.0.0.1:55801        ESTABLISHED     12',
            '  TCP    192.168.1.5:60004      10.0.0.9:5580          ESTABLISHED     13',
            '  TCP    127.0.0.1:60003        127.0.0.1:5580         TIME_WAIT       0',
        ])
        self.assertEqual(tool.count_established(output, 5580), 1)

    def test_nearest_rank_percentile(self):
        self.assertEqual(tool.percentile(list(range(1, 101)), 0.95), 95)
        self.assertEqual(tool.percentile([3, 1, 2], 0.5), 2)
        self.assertIsNone(tool.percentile([], 0.95))

    def test_the_server_log_is_read_in_order(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / 'server.log'
            lines = [json.dumps({'event': 'request_completed', 'request_id': 'r1'}), 'not json',
                     json.dumps({'event': 'change_stream_closed', 'request_id': 's1'})]
            log.write_text('\n'.join(lines) + '\n', encoding='utf-8')
            self.assertEqual([r['request_id'] for r in tool.read_log(log)], ['r1', 's1'])

    def test_streams_must_close_after_the_blocks_last_read_in_the_servers_order(self):
        def closed(rid):
            return {'event': 'change_stream_closed', 'request_id': rid}

        def read(rid):
            return {'event': 'request_completed', 'request_id': rid}

        records = [read('s1'), read('s2'), closed('s2'), read('last'), closed('s1')]
        self.assertEqual(tool.stream_problems(records, 'last', ['s1']), [])
        self.assertEqual(tool.stream_problems(records, 'last', ['s1', 's2']), ['stream s2 closed before the block ended'])
        self.assertEqual(tool.stream_problems(records, 'last', ['s3']), ['stream s3 has no close in the server log'])
        self.assertEqual(tool.stream_problems(records, 'nope', ['s1']), ['the marker read is not in the server log'])

    def test_a_read_over_the_limit_or_from_another_process_does_not_count(self):
        with mock.patch.object(tool, 'get', return_value=(120001.0, 200, b'{}', headers(**{tool.TOKEN_HEADER: 't'}))):
            self.assertEqual(tool.measure(1, '/x', 't')[1], 'over 120 s')
        with mock.patch.object(tool, 'get', return_value=(5.0, 200, b'{}', headers(**{tool.TOKEN_HEADER: 'other'}))):
            self.assertEqual(tool.measure(1, '/x', 't')[1], 'foreign')
        with mock.patch.object(tool, 'get', return_value=(5.0, 503, b'', headers(**{'X-Request-ID': 'x'}))):
            self.assertEqual(tool.measure(1, '/x', 't'), (5.0, 'foreign', 0, None, None))
        body = b'{"data": [1, 2, 3]}'
        with mock.patch.object(tool, 'get', return_value=(5.0, 200, body, headers(**{tool.TOKEN_HEADER: 't',
                                                                                     'X-Request-ID': 'r'}))):
            self.assertEqual(tool.measure(1, '/x', 't'), (5.0, 200, len(body), 'r', 3))

    def test_a_trickling_answer_is_cut_off_at_the_limit(self):
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header(tool.TOKEN_HEADER, 't')
                self.send_header('Content-Length', '100')
                self.end_headers()
                try:
                    for _ in range(100):                    # one byte every 50 ms: never idle, never done in time
                        self.wfile.write(b'x')
                        self.wfile.flush()
                        time.sleep(0.05)
                except OSError:
                    pass

            def log_message(self, *args):
                pass

        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with mock.patch.object(tool, 'READ_LIMIT', 0.3):
                began = time.perf_counter()
                result = tool.measure(server.server_port, '/x', 't')
            self.assertEqual(result[1], 'over 0.3 s')
            self.assertLess(time.perf_counter() - began, 2)
        finally:
            server.shutdown()
            server.server_close()

    def test_a_connection_count_reached_after_the_deadline_does_not_count(self):
        def late(port, timeout=10):
            time.sleep(0.3)
            return 4
        with mock.patch.object(tool, 'SETTLE', 0.2), mock.patch.object(tool, 'established', late):
            with self.assertRaises(tool.Invalid):
                tool.settle(1, 4, 0)
        with mock.patch.object(tool, 'established', lambda port, timeout=10: 4):
            tool.settle(1, 4, 0)

    def test_ctrl_c_only_sets_a_flag_that_stops_the_run_at_its_next_check(self):
        previous = signal.signal(signal.SIGINT, tool.on_interrupt)
        try:
            tool.check_interrupt()                          # nothing pressed yet
            signal.raise_signal(signal.SIGINT)              # no KeyboardInterrupt: the handler only sets the flag
            with self.assertRaises(tool.Invalid) as stopped:
                tool.check_interrupt()
            self.assertEqual(str(stopped.exception), 'interrupted')
            signal.raise_signal(signal.SIGINT)              # a second press is harmless too
            self.assertTrue(tool.STOP_REQUESTED)
        finally:
            signal.signal(signal.SIGINT, previous)
            tool.STOP_REQUESTED = False

    def test_a_broken_console_cannot_turn_a_stop_into_another_error(self):
        closed = io.StringIO()
        closed.close()                                      # writes raise ValueError, as a closed pipe raises OSError
        with mock.patch.object(tool, 'STOP_REQUESTED', True), mock.patch.object(sys, 'stderr', closed), \
                mock.patch.object(sys, 'stdout', closed):
            with self.assertRaises(tool.Invalid):
                tool.check_interrupt()
            tool.say('progress')
            # A failed stream becomes None, so later output and the flush at exit (status 120) skip it.
            self.assertIsNone(sys.stderr)
            self.assertIsNone(sys.stdout)
            sys.stderr = closed
            try:
                raise RuntimeError('boom')
            except RuntimeError:
                tool.say_traceback()
            self.assertIsNone(sys.stderr)
            tool.say('after', error=True)                   # nothing, and no fallback to stdout

    def test_the_verdict_uses_unrounded_p95s(self):
        # Nearest rank: the p95 of 20 values is the 19th, so two high values set it.
        obs = even([5.0] * 18 + [11.04] * 2, [5.0] * 18 + [10.0] * 2)
        report = tool.analyse(obs, 2, paired(obs), 20)
        self.assertEqual(report['reads']['history']['p95_ratio'], 1.104)
        self.assertFalse(report['reads']['history']['within_limit'])
        self.assertEqual(tool.decide(report, environment())[0], 'not met')

    def test_the_execution_page_target_still_applies(self):
        obs = even([2000.0] * 20, [2000.0] * 20)
        report = tool.analyse(obs, 2, paired(obs), 20)
        self.assertTrue(all(r['within_limit'] for r in report['reads'].values()))
        self.assertFalse(report['page_target_met'])
        self.assertEqual(tool.decide(report, environment())[0], 'not met')

    def test_a_missing_or_unpaired_read_makes_the_run_invalid(self):
        obs = even([10.0] * 20)
        report = tool.analyse(obs, 2, paired(obs, skip={'summary-4-1-3'}), 20)
        self.assertTrue(all(r['within_limit'] for r in report['reads'].values()))
        self.assertEqual(report['problems'], ['summary with 4 streams: 19 answered and paired of 20 expected'])
        self.assertEqual(tool.decide(report, environment())[0], 'invalid')
        self.assertEqual(len(tool.analyse(obs, 2, [], 20)['problems']), 6)

    def test_one_verdict_for_both_reports(self):
        obs = even([10.0] * 20)
        report = tool.analyse(obs, 2, paired(obs), 20)
        self.assertEqual(tool.decide(report, environment())[0], 'met')
        self.assertIn('**Budget 18 met**', tool.markdown(report, environment()))
        self.assertEqual(tool.decide(report, environment(decision_run=False))[0], 'not a decision run')
        # Met needs every timed execution-page read to hold 50 rows; one short read leaves the page target untested.
        obs[0]['rows'] = 11
        short = tool.analyse(obs, 2, paired(obs), 20)
        self.assertEqual((short['page_rows'], short['page_full']), ([11, 50], False))
        self.assertEqual(tool.decide(short, environment())[0], 'page target not exercised')
        self.assertIn('not decided', tool.markdown(short, environment()))
        self.assertEqual(tool.decide(report, environment(stopped='interrupted')),
                         ('invalid', '**Invalid run**: interrupted'))

    def test_the_window_is_the_days_asked_for_up_to_the_configured_maximum_range(self):
        self.assertEqual(tool.window_hours(None, 744), 720)             # 30 days by default
        self.assertEqual(tool.window_hours(None, 24), 24)               # or a shorter configured maximum
        self.assertEqual(tool.window_hours(31, 744), 744)
        self.assertEqual(tool.window_hours(180, 4320), 4320)            # past 31 days when the configuration allows
        with self.assertRaisesRegex(tool.Invalid, r'--days 32 is longer than .* 744 hours \(31 days\)'):
            tool.window_hours(32, 744)                                  # never quietly shortened
        self.assertEqual(tool.day_count('365'), 365)
        for value in ('0', '-1'):
            with self.assertRaises(argparse.ArgumentTypeError):
                tool.day_count(value)
        chosen = {'hours': 4320, 'executions_sampled': 200, 'reads': {case: {'rows': 50} for case in tool.READS},
                  'window': {'from': '2026-06-07T09:00:00Z', 'to': '2026-12-04T09:00:00Z'}}
        obs = even([10.0] * 20)
        text = tool.markdown(tool.analyse(obs, 2, paired(obs), 20), environment(reads=chosen))
        self.assertIn('Window: 2026-06-07T09:00:00Z to 2026-12-04T09:00:00Z (180 days)', text)

    def test_a_stream_ended_by_its_last_chunk_stops_its_reader_even_while_connected(self):
        hold = threading.Event()

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def do_GET(self):
                self.send_response(200)
                self.send_header('Content-Type', 'text/event-stream')
                self.send_header('Transfer-Encoding', 'chunked')
                self.send_header(tool.TOKEN_HEADER, 't')
                self.send_header('X-Request-ID', 'stream-1')
                self.end_headers()
                frame = b'event: resync\ndata: {}\n\n'
                self.wfile.write(b'%x\r\n%s\r\n' % (len(frame), frame))
                if self.server.finish:
                    self.wfile.write(b'0\r\n\r\n')          # the last chunk, with the connection kept open
                self.wfile.flush()
                hold.wait(5)

            def log_message(self, *args):
                pass

        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            server.finish = True
            ended = tool.Reader(server.server_port, 't')
            ended.start()
            ended.join(5)
            self.assertEqual((ended.status, ended.first, ended.request_id), (200, 'resync', 'stream-1'))
            self.assertFalse(ended.is_alive())
            ended.close()
            server.finish = False
            held = tool.Reader(server.server_port, 't')
            held.start()
            held.opened.wait(5)
            self.assertTrue(held.is_alive())
            foreign = tool.Reader(server.server_port, 'not ours')
            foreign.start()
            foreign.opened.wait(5)
            self.assertEqual((foreign.status, foreign.request_id), ('foreign', None))
            # Closing sends the server a FIN; as the dashboard's server does, the stub then ends its side.
            held.close()
            foreign.close()
            hold.set()
            held.join(5)
            self.assertEqual((held.first, held.is_alive()), ('resync', False))
        finally:
            hold.set()
            server.shutdown()
            server.server_close()

    def test_stop_ends_a_child_that_does_not_exit(self):
        child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
        tool.stop(child, wait=10)
        self.assertIsNotNone(child.returncode)


if __name__ == '__main__':
    unittest.main()
