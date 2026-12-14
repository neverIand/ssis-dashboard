"""Execute the child-observation page SQL against temporary sources.

Pairing is checked against an independent Python control over the same rows,
for every cursor page of both orders and directions.
"""
from collections import defaultdict
import os
from pathlib import Path
import unittest

import pyodbc

from dashboard import create_app
from dashboard.db import load_query
from dashboard.timestamps import (SQL_SS_TIMESTAMPOFFSET, Timestamp, decode_datetimeoffset, parse_timestamp,
                                  sql_timestamp)


CONFIG = os.environ.get('SSIS_DASHBOARD_NATIVE_TEST_CONFIG')
BASE_TICKS = parse_timestamp('2026-10-01T00:00:00Z').utc_ticks
EXECUTION = 7
SOURCES = """
CREATE TABLE #child_executions(execution_id bigint PRIMARY KEY);
INSERT #child_executions VALUES(7),(8),(9);
CREATE TABLE #child_events(event_message_id bigint NULL,operation_id bigint NOT NULL,message_time datetimeoffset(7) NOT NULL,
 event_name nvarchar(1024),package_name nvarchar(260),package_path nvarchar(max) COLLATE Latin1_General_100_CI_AS_SC,
 execution_path nvarchar(max) COLLATE Latin1_General_100_CI_AS_SC,message_source_id nvarchar(38),
 message_source_name nvarchar(4000),message_source_type smallint);
CREATE INDEX IX_child_events_id ON #child_events(operation_id,event_message_id);
"""


def keyed(path, source='s', package='Child.dtsx', source_type=40):
    return dict(package_name=package, execution_path=path, message_source_id=source, message_source_type=source_type)


def build_events():
    """Repeated, ambiguous, distant and unidentified child identities."""
    events, state = [], {'id': 1000, 'tick': 0}

    def add(name, key, *, operation=EXECUTION, identified=True, package_path='\\Package', tick=None, id_step=1):
        state['id'] += id_step
        state['tick'] += 10
        events.append(dict(event_message_id=state['id'] if identified else None, operation_id=operation,
                           message_time=BASE_TICKS + (state['tick'] if tick is None else tick), event_name=name,
                           package_path=package_path, message_source_name='Call', **key))

    def noise(count):
        for index in range(count):
            # Same-shape posts of another key and non-child events; both lie
            # between neighbors and must be passed over without pairing.
            add('OnPostExecute', keyed('\\Parent\\Noise', 'n'))
            add('OnInformation', keyed('\\Parent\\A', 'a'), package_path='\\Package\\Task')
            add('OnPreExecute', keyed('\\Parent\\A', 'a'), operation=8)

    a, spaced, untyped = keyed('\\Parent\\A', 'a'), keyed('\\Parent\\A ', 'a'), keyed('\\Parent\\B', 'b', source_type=None)
    tainted, far, ambiguous = keyed('\\Parent\\C', 'c'), keyed('\\Parent\\Far', 'f'), keyed('\\Parent\\Twice', 't')
    add('OnPreExecute', ambiguous)
    noise(700)
    for index in range(40):
        add('OnPreExecute', a)
        add('OnPreExecute', spaced if index % 3 else untyped)
        if index % 7 != 3:
            add('OnPostExecute', a, tick=state['tick'] - 15 if index == 5 else None)
        if index % 9 == 4:
            add('OnPreExecute', a)
        add('OnPostExecute', spaced if index % 3 else untyped)
        add('OnPreExecute', tainted)
        add('OnPostExecute', tainted)
        add('OnPreExecute', keyed('\\Parent\\Unkeyed', None))
        add('OnPreExecute', keyed('\\Parent\\Unnamed', 'u', package=None))
        add('OnPreExecute', a, tick=state['tick'])
        add('OnPostExecute', a, tick=state['tick'])
        noise(index % 4)
    # Repeating early start times scatter one time-ordered page across the ID
    # range, with unselected same-key starts/posts between its rows.
    wrap = keyed('\\Parent\\Wrap', 'w')
    for index in range(60):
        add('OnPreExecute', wrap, tick=(index % 6) * 7)
        add('OnInformation', wrap, package_path='\\Package\\Task')
        if index % 5 != 2:
            add('OnPostExecute', wrap, tick=(index % 6) * 7 + 3)
        noise(1)
    # Same-key starts tied at the earliest time share a time-ordered page with
    # off-page starts between them, each 80 events from its neighbors: a gap
    # search needs more than one batch from each end, and the high end must
    # find the off-page start without a post, not the low end's post.
    spread = keyed('\\Parent\\Spread', 'p')
    for index in range(9):
        add('OnPreExecute', spread, tick=0 if index % 3 == 0 else 7 + index)
        if index % 3 != 2:
            add('OnPostExecute', spread)
        noise(40)

    def filler(count):
        for index in range(count):
            add('OnInformation', a, package_path='\\Package\\Task')

    # Wide gaps (beyond one search pass) whose only post lies exactly one batch
    # of 64 IDs past the low end, then exactly one batch short of the high end:
    # each must be read by the range that continues the previous one.
    edge = keyed('\\Parent\\Edge', 'e')
    add('OnPreExecute', edge)
    filler(64)
    add('OnPostExecute', edge)
    filler(100)
    add('OnPreExecute', edge)
    filler(100)
    add('OnPostExecute', edge)
    filler(64)
    add('OnPreExecute', edge)
    add('OnPostExecute', edge)
    # A short gap of one key, read whole in the first pass, inside another
    # key's wide gap that a later pass reads: the inner post is read twice.
    outer, inner = keyed('\\Parent\\Outer', 'o'), keyed('\\Parent\\Inner', 'i')
    add('OnPreExecute', outer)
    filler(70)
    add('OnPreExecute', inner)
    add('OnPostExecute', inner)
    add('OnPreExecute', inner)
    add('OnPostExecute', inner)
    filler(70)
    add('OnPreExecute', outer)
    add('OnPostExecute', outer)
    add('OnPostExecute', tainted, identified=False)
    add('OnPreExecute', keyed('\\Parent\\Hidden', 'h'), identified=False)
    add('OnPreExecute', far)
    add('OnPreExecute', ambiguous)
    add('OnPostExecute', ambiguous)
    noise(900)
    add('OnPostExecute', far, id_step=10**12)
    add('OnPostExecute', a)
    # A last start whose post ends the execution: its forward window is short.
    lone = keyed('\\Parent\\Lone', 'l')
    add('OnPreExecute', lone)
    add('OnPostExecute', lone)
    return events


def control(events, sort, descending):
    rows = [e for e in events if e['operation_id'] == EXECUTION]
    starts = [e for e in rows if e['event_name'] == 'OnPreExecute' and e['package_path'] == '\\Package'
              and '\\' in e['execution_path'][1:] and e['event_message_id'] is not None]
    starts.sort(key=lambda e: (e['message_time'], e['event_message_id']) if sort == 'time' else e['event_message_id'],
                reverse=descending)
    groups = defaultdict(list)
    for e in rows:
        if e['package_path'] == '\\Package' and e['event_name'] in ('OnPreExecute', 'OnPostExecute'):
            groups[tuple(e[k] for k in ('package_name', 'execution_path', 'message_source_id', 'message_source_type'))].append(e)
    ends = {}
    for key, sequence in groups.items():
        if key[0] is None or key[2] is None or any(e['event_message_id'] is None for e in sequence):
            continue
        sequence.sort(key=lambda e: e['event_message_id'])
        for index, e in enumerate(sequence):
            previous = sequence[index - 1] if index else None
            following = sequence[index + 1] if index + 1 < len(sequence) else None
            if (e['event_name'] == 'OnPreExecute' and (previous is None or previous['event_name'] != 'OnPreExecute')
                    and following is not None and following['event_name'] == 'OnPostExecute'
                    and following['message_time'] >= e['message_time']):
                ends[e['event_message_id']] = following['message_time']
    return [(s['event_message_id'], s['package_name'], s['execution_path'], s['message_source_name'],
             s['message_source_type'], s['message_time'], ends.get(s['event_message_id'])) for s in starts]


@unittest.skipUnless(CONFIG, 'Set SSIS_DASHBOARD_NATIVE_TEST_CONFIG to run native SQL tests.')
class ChildPairingSQLTests(unittest.TestCase):
    def setUp(self):
        app = create_app({'LOG_LEVEL': 'CRITICAL'}, config_path=str(Path(CONFIG).resolve()))
        self.connection = pyodbc.connect(app.config['CONNECTION_STRING']['main'], timeout=5)
        self.addCleanup(self.connection.close)
        self.connection.timeout = 30
        self.connection.add_output_converter(SQL_SS_TIMESTAMPOFFSET, decode_datetimeoffset)
        self.cursor = self.connection.cursor()
        self.addCleanup(self.cursor.close)
        self.run_batch(SOURCES)
        self.events = build_events()
        self.cursor.fast_executemany = False
        self.cursor.executemany(
            'INSERT #child_events VALUES(?,?,CONVERT(datetimeoffset(7),?),?,?,?,?,?,?,?)',
            [(e['event_message_id'], e['operation_id'], sql_timestamp(Timestamp(e['message_time'])), e['event_name'],
              e['package_name'], e['package_path'], e['execution_path'], e['message_source_id'],
              e['message_source_name'], e['message_source_type']) for e in self.events])

    def run_batch(self, sql, parameters=()):
        self.cursor.execute(sql, tuple(pyodbc.BinaryNull if p is None else p for p in parameters))
        rows = []
        while True:
            if self.cursor.description:
                names = [c[0] for c in self.cursor.description]
                rows = [dict(zip(names, row)) for row in self.cursor.fetchall()]
            if not self.cursor.nextset():
                return rows

    def query(self, resource, parameters):
        self.run_batch('DROP TABLE IF EXISTS #child_page;')
        sql = load_query(resource).replace('catalog.executions', '#child_executions').replace('catalog.event_messages', '#child_events')
        self.assertNotIn('catalog.', sql)
        return self.run_batch(sql, parameters)

    def chain(self, sort, descending, take=7, upper=None):
        fence = self.query('api-children-fence.sql', (EXECUTION,))[0]
        if upper is not None:
            fence['upper_id'] = upper
        actual, last, last_time = [], None, None
        for _ in range(100):
            rows = self.query('api-children-page.sql', (EXECUTION, take + 1, fence['upper_id'], last, last_time,
                                                         int(sort == 'time'), int(descending)))
            self.assertTrue(all(r['has_unidentified_starts'] for r in rows))
            page = [r for r in rows if not r['page_empty']][:take]
            actual.extend((r['observation_id'], r['package_name'], r['execution_path'], r['source_name'], r['source_type'],
                           r['started_at'].utc_ticks, None if r['ended_at'] is None else r['ended_at'].utc_ticks) for r in page)
            if len(rows) <= take:
                return fence, actual
            last = page[-1]['observation_id']
            last_time = sql_timestamp(page[-1]['started_at']) if sort == 'time' else None
        self.fail('Unbounded or non-progressing cursor chain')

    def test_fixture_covers_each_pairing_outcome(self):
        expected = control(self.events, 'id', False)
        ends = [row[6] for row in expected]
        self.assertGreater(sum(e is not None for e in ends), 40)
        self.assertGreater(sum(e is None for e in ends), 40)
        far = [row for row in expected if row[2] == '\\Parent\\Far']
        self.assertIsNotNone(far[0][6])
        self.assertEqual([row[6] for row in expected if row[2] == '\\Parent\\Twice'], [None, None])
        self.assertTrue(all(row[6] is None for row in expected if row[2] == '\\Parent\\C'))
        self.assertIsNotNone([row for row in expected if row[2] == '\\Parent\\Lone'][0][6])
        self.assertEqual([row[6] is not None for row in expected if row[2] == '\\Parent\\Spread'],
                         [True, True, False, False, True, False, False, True, False])

    def test_every_page_of_both_orders_matches_independent_pairing(self):
        for sort in ('id', 'time'):
            for descending in (False, True):
                with self.subTest(sort=sort, descending=descending):
                    fence, actual = self.chain(sort, descending)
                    self.assertTrue(fence['has_unidentified_starts'])
                    self.assertEqual(actual, control(self.events, sort, descending))

    def test_post_above_the_start_fence_still_pairs(self):
        # A fence taken before the last start: Far's post lies above it, beyond
        # its 64-event window, so only the forward walk past the fence finds it.
        events = [e for e in self.events if e['operation_id'] == EXECUTION and e['event_message_id'] is not None]
        lone = next(e['event_message_id'] for e in events if e['execution_path'] == '\\Parent\\Lone')
        upper = max(e['event_message_id'] for e in events if e['event_name'] == 'OnPreExecute'
                    and e['package_path'] == '\\Package' and e['event_message_id'] < lone)
        far_post = next(e['event_message_id'] for e in events
                        if e['execution_path'] == '\\Parent\\Far' and e['event_name'] == 'OnPostExecute')
        self.assertGreater(far_post, upper)
        _, actual = self.chain('id', True, take=200, upper=upper)
        expected = [row for row in control(self.events, 'id', True) if row[0] <= upper]
        self.assertIsNotNone([row for row in expected if row[2] == '\\Parent\\Far'][0][6])
        self.assertEqual(actual, expected)

    def separate_page(self, rows, key, change=None):
        # Rows of one key in execution 9, alone on its page; change edits the page SQL.
        self.cursor.executemany(
            'INSERT #child_events VALUES(?,9,CONVERT(datetimeoffset(7),?),?,?,?,?,?,?,?)',
            [(i, sql_timestamp(Timestamp(BASE_TICKS + i % 10**9)), name, key['package_name'], path, key['execution_path'],
              key['message_source_id'], 'Call', key['message_source_type']) for i, name, path in rows])
        fence = self.query('api-children-fence.sql', (9,))[0]
        sql = load_query('api-children-page.sql').replace('catalog.executions', '#child_executions').replace(
            'catalog.event_messages', '#child_events')
        if change:
            sql = change(sql)
        self.run_batch('DROP TABLE IF EXISTS #child_page;')
        return [r for r in self.run_batch(sql, (9, 8, fence['upper_id'], None, None, 0, 1)) if not r['page_empty']]

    def test_starts_at_the_top_of_the_bigint_range(self):
        # Two starts 138 events and a post apart, the second at the largest
        # bigint: after the high end finds the post, the low end's next search
        # step must not overflow.
        top = 2**63 - 1
        rows = ([(top - 140, 'OnPreExecute', '\\Package')] + [(top - 140 + i, 'OnInformation', '\\Package\\Task') for i in range(1, 139)]
                + [(top - 1, 'OnPostExecute', '\\Package'), (top, 'OnPreExecute', '\\Package')])
        page = self.separate_page(rows, keyed('\\Parent\\Top', 'z'))
        self.assertEqual([r['observation_id'] for r in page], [top, top - 140])
        self.assertIsNone(page[0]['ended_at'])
        self.assertEqual(page[1]['ended_at'].utc_ticks, BASE_TICKS + (top - 1) % 10**9)

    def test_gap_closes_when_its_last_message_disappears(self):
        # The low end finds the post and the post is then deleted after every
        # pass: the high end, with no message of the execution left to reach,
        # must close the gap at once instead of walking 10^12 IDs, and the
        # start keeps the post it found.
        far = 10**12 + 100
        rows = [(100, 'OnPreExecute', '\\Package'), (101, 'OnPostExecute', '\\Package'),
                (far, 'OnInformation', '\\Package\\Task'), (far + 1, 'OnPreExecute', '\\Package')]
        marker = '    UPDATE g SET\n        low_found'

        def delete_post(sql):
            self.assertEqual(sql.count(marker), 1)
            return sql.replace(marker, 'DELETE #child_events WHERE event_message_id = 101;\n' + marker)
        page = self.separate_page(rows, keyed('\\Parent\\Vanish', 'v'), delete_post)
        self.assertEqual([r['observation_id'] for r in page], [far + 1, 100])
        self.assertIsNone(page[0]['ended_at'])
        self.assertEqual(page[1]['ended_at'].utc_ticks, BASE_TICKS + 101)

    def test_window_keeps_its_count_when_a_captured_event_disappears(self):
        # A start, 64 other events, then its post: the forward window is full,
        # so the walk must still find the post when one captured event is
        # deleted before the window is matched.
        start = 5_000_000
        key = keyed('\\Parent\\Deleted', 'd')
        rows = ([(start, 'OnPreExecute', '\\Package')] + [(start + i, 'OnInformation', '\\Package\\Task') for i in range(1, 65)]
                + [(start + 65, 'OnPostExecute', '\\Package')])
        self.cursor.executemany(
            'INSERT #child_events VALUES(?,9,CONVERT(datetimeoffset(7),?),?,?,?,?,?,?,?)',
            [(i, sql_timestamp(Timestamp(BASE_TICKS + i)), name, key['package_name'], path, key['execution_path'],
              key['message_source_id'], 'Call', key['message_source_type']) for i, name, path in rows])
        fence = self.query('api-children-fence.sql', (9,))[0]
        sql = load_query('api-children-page.sql').replace('catalog.executions', '#child_executions').replace(
            'catalog.event_messages', '#child_events')
        self.assertEqual(sql.count('UPDATE k SET before_id = w.'), 1)
        sql = sql.replace('UPDATE k SET before_id = w.', f'DELETE #child_events WHERE event_message_id = {start + 1};\nUPDATE k SET before_id = w.')
        self.run_batch('DROP TABLE IF EXISTS #child_page;')
        page = [r for r in self.run_batch(sql, (9, 8, fence['upper_id'], None, None, 0, 1)) if not r['page_empty']]
        self.assertEqual([r['observation_id'] for r in page], [start])
        self.assertIsNotNone(page[0]['ended_at'])
        self.assertEqual(page[0]['ended_at'].utc_ticks, BASE_TICKS + start + 65)
