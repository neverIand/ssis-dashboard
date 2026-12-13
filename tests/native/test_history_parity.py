"""Run both History forms, and each form's fence and page, over the same boundary fixtures.

The exact and pattern statements are hand-tuned separately (decision D1 of the 12 December review), so their shared
filter and projection are compared here rather than generated from one source. One catalog holds every boundary:
letter-case and trailing-space spellings of one identity, LIKE metacharacters, the longest exact names, wide Unicode,
every status, unstarted and failed runs, event and logging rows that must be ignored, and identities interleaved by
ID. Each check compares whole rows:

- each form's fence equals the highest ID its page selects with no fence, or none when the page selects nothing;
- a pattern that spells a name literally returns the exact form's rows, apart from names with other trailing spaces,
  which `=` pads and LIKE does not;
- every row of a wildcard pattern equals the exact form's row for the same execution, estimate included.
"""
from contextlib import contextmanager
import os
from pathlib import Path
import unittest

import pyodbc

from dashboard import create_app
from dashboard.db import load_query
from dashboard.timestamps import (SQL_SS_TIMESTAMPOFFSET, Timestamp, decode_datetimeoffset, parse_timestamp,
                                  sql_timestamp)


CONFIG = os.environ.get('SSIS_DASHBOARD_NATIVE_TEST_CONFIG')
BASE = parse_timestamp('2026-10-01T00:00:00Z').utc_ticks
SECOND = 10**7
NO_FENCE = 2**63 - 1
ALL_STATUSES = tuple(range(1, 10))
# Catalog name columns use the SSISDB collation; DATABASE_DEFAULT gives the temporary copies the same one.
SOURCES = """
CREATE TABLE #p_executions(execution_id bigint PRIMARY KEY, folder_name nvarchar(128) COLLATE DATABASE_DEFAULT,
 project_name nvarchar(128) COLLATE DATABASE_DEFAULT, package_name nvarchar(260) COLLATE DATABASE_DEFAULT,
 project_lsn bigint, environment_folder_name nvarchar(128) COLLATE DATABASE_DEFAULT,
 environment_name nvarchar(128) COLLATE DATABASE_DEFAULT, status int, created_time datetimeoffset(7),
 start_time datetimeoffset(7), end_time datetimeoffset(7));
CREATE TABLE #p_events(operation_id bigint, event_name nvarchar(1024));
CREATE TABLE #p_parameters(execution_id bigint, object_type smallint, parameter_name nvarchar(128),
 parameter_value sql_variant);
"""
# Canonical spellings. Each variant shares an identity with its canonical spelling under the catalog collation
# (letter case; trailing spaces in one field at a time), and each lookalike is its own identity that differs in one
# field and that a pattern escaping that field wrongly would also match.
IDENTITIES = {
    'plain': ('Finance', 'Load', 'Daily.dtsx'),
    'metacharacters': ('F_1~', 'P%[x]', 'Pkg_[a]%~.dtsx'),
    'longest': ('f' * 128, 'p' * 128, 'k' * 255 + '.dtsx'),
    'wide': ('财务\U0001F600', 'Ünïcode', 'パッケージ.dtsx'),
}
VARIANTS = {
    'plain': [('FINANCE', 'load', 'DAILY.DTSX'), ('Finance ', 'Load', 'Daily.dtsx'), ('Finance', 'Load ', 'Daily.dtsx'),
              ('Finance', 'Load', 'Daily.dtsx  ')],
    'metacharacters': [],
    'longest': [],
    'wide': [('财务\U0001F600', 'ÜNÏCODE', 'パッケージ.DTSX')],
}
LOOKALIKES = [('FX1~', 'P%[x]', 'Pkg_[a]%~.dtsx'), ('F_1~', 'Pz[x]', 'Pkg_[a]%~.dtsx'),
              ('F_1~', 'P%[x]', 'PkgX[a]%~.dtsx')]
# Seven successes end together, with durations of 1 to 7 seconds in ascending ID order, before a running target with
# a lower ID: its five samples are the five highest IDs (25 seconds); the opposite tie-break at the cutoff gives 20,
# and sampling under the page's ID fence gives none.
TIES = ('Ties', 'T', 'Tie.dtsx')
INTEGERS = ('execution_id', 'project_lsn', 'status', 'warning_count', 'error_count', 'logging_level', 'logging_rows',
            'estimate_sample_count')
NULLABLE = {'project_lsn', 'logging_level'}
# Every ID is above the int range, so each continuation key and fence needs bigint.
ID_BASE = 2**31
NEWER = ID_BASE + 10**6


def build_catalog():
    """Interleaved executions of every spelling, with event and logging rows of every kind."""
    spellings = [spelling for key in IDENTITIES for spelling in [IDENTITIES[key], *VARIANTS[key]]] + LOOKALIKES
    executions, events, parameters = [], [], []
    for index in range(len(spellings) * 24):
        identifier = ID_BASE + index + 1
        cycle, offset = divmod(index, len(spellings))
        folder, project, package = spellings[offset]
        # Every spelling gets every status over its cycles, and successes often enough for full estimates.
        status = 7 if (cycle + offset) % 2 == 0 else ALL_STATUSES[(cycle + offset) // 2 % 9]
        # Sub-millisecond parts down to one 100-ns tick in every timestamp column.
        start = None if index % 13 == 4 else BASE + index * 30 * SECOND + index % 11
        duration = (3 * SECOND + index % 7, 0, 45 * SECOND, None, -SECOND)[index % 5]
        end = None if start is None or duration is None else start + duration
        if index % 17 == 2 and end is not None:
            end = start + 4000 * SECOND  # ends after many later starts
        executions.append((identifier, folder, project, package, 100 + index % 3, None if index % 4 else 'Env',
                           None if index % 4 else 'Prod', status, BASE + index * 30 * SECOND - SECOND + index % 13,
                           start, end))
        events += [(identifier, 'OnWarning')] * (index % 3) + [(identifier, 'OnError')] * (index % 2 + (index % 10 == 1))
        events += [(identifier, 'OnInformation'), (identifier, 'OnPreExecute')][:index % 3]
        if index % 4:
            parameters.append((identifier, 50, 'LOGGING_LEVEL', index % 4))
        parameters += [(identifier, 20, 'LOGGING_LEVEL', 3), (identifier, 50, 'CALLER_INFO', 'x')][:index % 3]
    # Each spelling's newest run, and so each fence, has the first or the last status.
    for offset, (folder, project, package) in enumerate(spellings):
        position = len(executions) + 1
        executions.append((ID_BASE + position, folder, project, package, 100, None, None, (9, 1)[offset % 2],
                           BASE + position * 30 * SECOND - SECOND, BASE + position * 30 * SECOND, None))
    ended = BASE + (len(executions) + 10) * 30 * SECOND
    executions.append((ID_BASE + len(executions) + 1, *TIES, 100, None, None, 2, ended, ended + SECOND, None))
    for seconds in range(1, 8):
        executions.append((ID_BASE + len(executions) + 1, *TIES, 100, None, None, 7, ended - 9 * SECOND,
                           ended - seconds * SECOND, ended))
    return executions, events, parameters


def literal(name):
    """A LIKE pattern that matches the name's own characters."""
    return name.replace('[', '[[]').replace('%', '[%]').replace('_', '[_]')


@unittest.skipUnless(CONFIG, 'Set SSIS_DASHBOARD_NATIVE_TEST_CONFIG to run native SQL tests.')
class HistoryParityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app = create_app({'LOG_LEVEL': 'CRITICAL'}, config_path=str(Path(CONFIG).resolve()))
        # Registered as soon as each is open, so a failure while loading the fixture still closes them.
        cls.connection = pyodbc.connect(app.config['CONNECTION_STRING']['main'], timeout=5)
        cls.addClassCleanup(cls.connection.close)
        cls.connection.timeout = 30
        cls.connection.add_output_converter(SQL_SS_TIMESTAMPOFFSET, decode_datetimeoffset)
        cls.cursor = cls.connection.cursor()
        cls.addClassCleanup(cls.cursor.close)
        cls.run_batch(SOURCES)
        executions, events, parameters = build_catalog()
        cls.insert(executions)
        cls.cursor.executemany('INSERT #p_events VALUES(?,?)', events)
        cls.cursor.executemany('INSERT #p_parameters VALUES(?,?,?,?)', parameters)
        cls.executions, cls.events = executions, events
        cls.logging = {row[0]: row[3] for row in parameters if row[1:3] == (50, 'LOGGING_LEVEL')}

    @classmethod
    def insert(cls, executions):
        stamp = lambda ticks: None if ticks is None else sql_timestamp(Timestamp(ticks))
        cls.cursor.executemany(
            'INSERT #p_executions VALUES(?,?,?,?,?,?,?,?,CONVERT(datetimeoffset(7),?),CONVERT(datetimeoffset(7),?),'
            'CONVERT(datetimeoffset(7),?))', [(*row[:8], *map(stamp, row[8:])) for row in executions])

    @contextmanager
    def newer(self, names, status):
        """A matching execution above every fence, removed on leaving even after a failure."""
        self.insert([(NEWER, *names, 100, None, None, status, BASE, None, None)])
        try:
            yield
        finally:
            self.run_batch('DELETE #p_executions WHERE execution_id = ?', (NEWER,))

    @classmethod
    def run_batch(cls, sql, parameters=()):
        cls.cursor.execute(sql, parameters)
        rows = []
        while True:
            if cls.cursor.description:
                names = [c[0] for c in cls.cursor.description]
                rows = [dict(zip(names, row)) for row in cls.cursor.fetchall()]
            if not cls.cursor.nextset():
                return rows

    def query(self, resource, parameters):
        sql = load_query(resource)
        for source, target in (('catalog.executions', '#p_executions'), ('catalog.event_messages', '#p_events'),
                               ('catalog.execution_parameter_values', '#p_parameters')):
            sql = sql.replace(source, target)
        self.assertNotIn('catalog.', sql)
        return self.run_batch('DROP TABLE IF EXISTS #history_page, #history_counts, #history_rows, #history_successes,'
                              ' #history_scopes;\n' + sql, parameters)

    def bind(self, names, statuses):
        return (*names, *statuses, *([statuses[0]] * (9 - len(statuses))))

    def fence(self, form, names, statuses):
        resource = 'api-history-pattern' if form == 'pattern' else 'api-history'
        return self.query(resource + '-fence.sql', self.bind(names, statuses))[0]['upper_id']

    def walk(self, form, names, statuses, *, descending=True, take=50, upper=NO_FENCE):
        """Every row of the form's page chain, unfenced unless upper is given."""
        resource = 'api-history-pattern' if form == 'pattern' else 'api-history'
        rows, last = [], 0
        for _ in range(200):
            page = self.query(resource + '-page.sql', (*self.bind(names, statuses), take + 1, upper, last,
                                                       int(descending)))
            self.assertLessEqual(len(page), take + 1)
            # The API accepts these columns only as Python integers (a decimal 1 would compare equal to 1).
            for row in page:
                for column in INTEGERS:
                    self.assertIn(type(row[column]), (int, type(None)) if column in NULLABLE else (int,), column)
            rows += page[:take]
            if len(page) <= take:
                return rows
            last = page[take - 1]['execution_id']
        self.fail('Non-progressing history chain')

    def selections(self):
        for key, canonical in IDENTITIES.items():
            for spelling in (canonical, *VARIANTS[key]):
                yield key, spelling
        for spelling in LOOKALIKES:
            yield 'lookalike', spelling
        yield 'ties', TIES

    def expected_ids(self, names, statuses, operator='LIKE'):
        """IDs, newest first, that a plain comparison over the fixture's own columns (and collation) selects."""
        return [row['execution_id'] for row in self.run_batch(
            f'SELECT execution_id FROM #p_executions WHERE folder_name {operator} ? AND project_name {operator} ?'
            f' AND package_name {operator} ? AND status IN (' + ', '.join('?' * len(statuses)) + ')'
            ' ORDER BY execution_id DESC', (*names, *statuses))]

    def test_fixture_reaches_each_boundary(self):
        # Every status, unstarted runs, sampled and unsampled estimates, logging present and absent.
        rows = self.walk('pattern', ('%', '%', '%'), ALL_STATUSES)
        self.assertEqual(len(rows), len(self.executions))
        self.assertEqual({row['status'] for row in rows}, set(ALL_STATUSES))
        self.assertIn(None, {row['started_at'] for row in rows})
        self.assertTrue({0, 1, 5} <= {row['estimate_sample_count'] for row in rows})
        self.assertEqual([(row['warning_count'], row['error_count']) for row in rows],
                         [(self.events.count((row['execution_id'], 'OnWarning')),
                           self.events.count((row['execution_id'], 'OnError'))) for row in rows])
        self.assertTrue({1, 2} <= {row['warning_count'] for row in rows} & {row['error_count'] for row in rows})
        self.assertEqual([(row['logging_rows'], row['logging_level']) for row in rows],
                         [(1, self.logging[row['execution_id']]) if row['execution_id'] in self.logging else (0, None)
                          for row in rows])
        self.assertEqual(set(self.logging.values()), {1, 2, 3})
        self.assertEqual(max(len(row['package_name']) for row in rows), 260)
        # The projected source columns, timestamps included, are the fixture's own values.
        ticks = lambda value: None if value is None else value.utc_ticks
        self.assertEqual([(row['execution_id'], row['folder_name'], row['project_name'], row['package_name'],
                           row['project_lsn'], row['environment_folder_name'], row['environment_name'], row['status'],
                           ticks(row['created_at']), ticks(row['started_at']), ticks(row['ended_at'])) for row in rows],
                         sorted(self.executions, reverse=True))
        self.assertGreater(min(row['execution_id'] for row in rows), 2**31 - 1)

    def test_each_forms_fence_bounds_exactly_what_its_page_selects(self):
        selections = [('exact', spelling) for _, spelling in self.selections()]
        selections += [('pattern', tuple(map(literal, spelling))) for _, spelling in self.selections()]
        selections += [('pattern', names) for names in (('%', '%', '%'), ('F_1~', '%', '%'), ('%', 'P_[[]x]', '%[[]a]%'),
                                                         ('nothing', '%', '%'))]
        selections += [('exact', ('nothing', 'Load', 'Daily.dtsx'))]
        for form, names in selections:
            for statuses in (ALL_STATUSES, ALL_STATUSES[::-1], (2, 7), (4,)):
                with self.subTest(form=form, names=names, statuses=statuses):
                    fence, rows = self.fence(form, names, statuses), self.walk(form, names, statuses)
                    self.assertEqual(fence, max((row['execution_id'] for row in rows), default=None))
        # A matching execution that arrives after the first page stays above the saved fence in both directions.
        for form, names in (('exact', IDENTITIES['plain']), ('pattern', tuple(map(literal, IDENTITIES['plain']))),
                            ('pattern', ('%', '%', '%'))):
            with self.subTest(form=form, names=names, newer=True):
                fence = self.fence(form, names, ALL_STATUSES)
                rows = self.walk(form, names, ALL_STATUSES)
                with self.newer(IDENTITIES['plain'], 1):
                    self.assertEqual(self.fence(form, names, ALL_STATUSES), NEWER)
                    for descending in (True, False):
                        fenced = self.walk(form, names, ALL_STATUSES, descending=descending, take=9, upper=fence)
                        self.assertEqual(fenced, rows if descending else rows[::-1])

    def test_every_status_slot_bounds_the_fence_and_the_page(self):
        # The newest execution's status sits in each of the nine bind positions in turn.
        for form, names in (('exact', IDENTITIES['plain']), ('pattern', tuple(map(literal, IDENTITIES['plain'])))):
            resource = 'api-history-pattern' if form == 'pattern' else 'api-history'
            with self.newer(IDENTITIES['plain'], 5):
                for turn in range(9):
                    statuses = ALL_STATUSES[turn:] + ALL_STATUSES[:turn]
                    with self.subTest(form=form, position=statuses.index(5)):
                        self.assertEqual(self.fence(form, names, statuses), NEWER)
                        page = self.query(resource + '-page.sql', (*self.bind(names, statuses), 2, NO_FENCE, 0, 1))
                        self.assertEqual(page[0]['execution_id'], NEWER)
                others = tuple(status for status in ALL_STATUSES if status != 5)
                self.assertLess(self.fence(form, names, others), NEWER)

    def test_a_literal_pattern_returns_the_exact_forms_rows(self):
        compared, padded = 0, 0
        for key, spelling in self.selections():
            for statuses in (ALL_STATUSES, (2, 7)):
                with self.subTest(names=spelling, statuses=statuses):
                    exact = self.walk('exact', spelling, statuses)
                    pattern = self.walk('pattern', tuple(map(literal, spelling)), statuses)
                    # The exact form selects what plain equality over the fixture selects, every padded field kept.
                    ids = self.expected_ids(spelling, statuses, '=')
                    self.assertEqual([row['execution_id'] for row in exact], ids)
                    self.assertEqual(self.fence('exact', spelling, statuses), ids[0])
                    # LIKE keeps trailing spaces on both sides; letter case follows the collation for both forms.
                    same = [row for row in exact if all(
                        row[column].casefold() == name.casefold()
                        for column, name in zip(('folder_name', 'project_name', 'package_name'), spelling))]
                    self.assertEqual(pattern, same)
                    # Both forms, ascending at their own fences, return the same rows in the opposite order.
                    for form, names, rows in (('exact', spelling, exact),
                                              ('pattern', tuple(map(literal, spelling)), pattern)):
                        if rows:
                            fence = self.fence(form, names, statuses)
                            self.assertEqual(fence, rows[0]['execution_id'])
                            self.assertEqual(self.walk(form, names, statuses, descending=False, take=20, upper=fence),
                                             rows[::-1])
                    compared += len(same)
                    padded += len(exact) - len(same)
        self.assertGreater(compared, 0)
        self.assertGreater(padded, 0)

    def test_every_wildcard_row_equals_the_exact_forms_row(self):
        exact = {}
        for _, spelling in self.selections():
            for row in self.walk('exact', spelling, ALL_STATUSES):
                # Each spelling of an identity selects the same rows, so a second copy must be identical.
                self.assertEqual(exact.setdefault(row['execution_id'], row), row)
        self.assertEqual(len(exact), len(self.executions))
        for descending in (True, False):
            for take in (3, 50):
                with self.subTest(descending=descending, take=take):
                    rows = self.walk('pattern', ('%', '%', '%'), ALL_STATUSES, descending=descending, take=take)
                    self.assertEqual(rows, sorted(exact.values(), key=lambda row: row['execution_id'],
                                                  reverse=descending))
        for names, statuses in ((('%', 'P%', '%'), (2, 7)), (('%', 'P%', '%'), (4,)), (('F_1~', '%', '%'), ALL_STATUSES),
                                # Selectors of the full 512 units, whose last characters decide membership.
                                (('%' * 505 + 'Finance', '%' * 508 + 'Load', '%' * 502 + 'Daily.dtsx'), ALL_STATUSES)):
            with self.subTest(names=tuple(name[-12:] for name in names), statuses=statuses):
                self.assertLessEqual(max(map(len, names)), 512)
                ids = self.expected_ids(names, statuses)
                self.assertTrue(ids)
                fence = self.fence('pattern', names, statuses)
                self.assertEqual(fence, ids[0])
                # Both directions at the saved fence, so each page branch applies the status filter.
                for descending in (True, False):
                    rows = self.walk('pattern', names, statuses, descending=descending, take=7, upper=fence)
                    order = ids if descending else ids[::-1]
                    self.assertEqual([row['execution_id'] for row in rows], order)
                    self.assertEqual(rows, [exact[identifier] for identifier in order])

    def test_tied_end_times_keep_the_highest_ids_at_the_cutoff(self):
        for form, names in (('exact', TIES), ('pattern', TIES)):
            with self.subTest(form=form):
                # The running target alone on its page at its own fence, which is below every sampled success.
                fence = self.fence(form, names, (2,))
                self.assertLess(fence, max(row[0] for row in self.executions if row[1:4] == TIES))
                rows = self.walk(form, names, (2,), upper=fence)
                self.assertEqual(len(rows), 1)
                total = rows[0]['estimate_total_ticks']
                self.assertEqual((rows[0]['estimate_sample_count'], None if total is None else int(total)),
                                 (5, 25 * SECOND))
