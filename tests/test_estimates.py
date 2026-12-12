"""Opt-in active-estimate cache (UX batch C4): lifetime, bound, recency and thread safety."""

from datetime import datetime, timezone
from decimal import Decimal
from threading import Thread
import unittest

from dashboard.estimates import MAX_ENTRIES, MISSING, EstimateCache, detail_estimate, page_estimates
from dashboard.timestamps import TICKS_PER_SECOND

START = datetime(2026, 12, 12, 1, 0, tzinfo=timezone.utc)
ITEM = {'execution_id': '7', 'started_at': '2026-12-12T01:00:00.0000000Z', 'ended_at': None}
CONFIG = {'API_ACTIVE_ESTIMATES_ENABLED': True}


class EstimateCacheTests(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.cache = EstimateCache(60, entries=3, clock=lambda: self.now)

    def test_values_including_no_sample_live_for_the_configured_seconds(self):
        stamp = self.cache.stamp()
        self.cache.put(('1', 's'), {'sample_count': 1}, stamp)
        self.cache.put(('2', 's'), None, stamp)
        self.assertEqual(self.cache.get(('1', 's')), {'sample_count': 1})
        self.assertIsNone(self.cache.get(('2', 's')))
        self.assertIs(self.cache.get(('1', 'other start')), MISSING)
        self.now = 59.9
        self.assertIsNone(self.cache.get(('2', 's')))
        self.now = 60
        self.assertIs(self.cache.get(('1', 's')), MISSING)
        self.assertIs(self.cache.get(('2', 's')), MISSING)
        self.assertEqual(len(self.cache), 0)

    def test_the_least_recently_used_entry_leaves_first_at_the_bound(self):
        stamp = self.cache.stamp()
        for key in ('1', '2', '3'):
            self.cache.put((key, 's'), key, stamp)
        self.cache.get(('1', 's'))
        self.cache.put(('4', 's'), '4', stamp)
        self.assertEqual(len(self.cache), 3)
        self.assertIs(self.cache.get(('2', 's')), MISSING)
        self.assertEqual([self.cache.get((key, 's')) for key in ('1', '3', '4')], ['1', '3', '4'])
        self.assertEqual(MAX_ENTRIES, 4096)

    def test_concurrent_writers_keep_the_bound(self):
        cache = EstimateCache(60, entries=50)
        threads = [Thread(target=lambda base=base: [cache.put((str(base * 1000 + i), 's'), i, cache.stamp()) for i in range(200)])
                   for base in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(len(cache), 50)

    def at(self, now):
        """The stamp a read beginning at `now` takes."""
        self.now = now
        return self.cache.stamp()

    def test_a_write_never_replaces_one_from_a_read_stamped_later(self):
        earlier, later = self.at(0), self.at(0.3)
        self.now = 2
        self.cache.put(('1', 's'), None, later)                # a later read found no sample
        self.cache.put(('1', 's'), {'sample_count': 1}, earlier)  # an earlier, slower read
        self.assertIsNone(self.cache.get(('1', 's')))
        self.cache.put(('2', 's'), 'unrelated', earlier)       # other keys are unaffected
        self.assertEqual(self.cache.get(('2', 's')), 'unrelated')

    def test_reads_sharing_a_clock_reading_are_ordered_by_their_stamps(self):
        for completion in ((0, 1), (1, 0)):
            self.cache = EstimateCache(60, entries=3, clock=lambda: self.now)
            stamps = [self.at(10), self.at(10)]
            for index in completion:
                self.cache.put(('1', 's'), index, stamps[index])
            self.assertEqual(self.cache.get(('1', 's')), 1, completion)

    def test_a_value_expires_a_lifetime_after_its_read_began(self):
        slow, slower = self.at(0), self.at(1)
        self.now = 50
        self.cache.put(('1', 's'), 'slow', slow)
        self.now = 59.9
        self.assertEqual(self.cache.get(('1', 's')), 'slow')
        self.now = 60
        self.assertIs(self.cache.get(('1', 's')), MISSING)
        self.now = 61
        self.cache.put(('2', 's'), 'slower than the lifetime', slower)
        self.assertEqual(len(self.cache), 0)

    def test_after_an_eviction_an_older_read_lives_only_its_own_lifetime(self):
        older, newer = self.at(5), self.at(10)
        self.cache.put(('1', 's'), 'newer', newer)
        for key in ('2', '3', '4'):
            self.cache.put((key, 's'), key, newer)             # evicts 1
        self.cache.put(('1', 's'), 'older', older)
        self.now = 64.9
        self.assertEqual(self.cache.get(('1', 's')), 'older')
        self.now = 65
        self.assertIs(self.cache.get(('1', 's')), MISSING)


def estimate_row(count):
    return {'execution_id': 7, 'started_at': START, 'estimate_sample_count': count,
            'estimate_total_ticks': Decimal(60 * TICKS_PER_SECOND * count) if count else None}


class EstimateReadOrderTests(unittest.TestCase):
    """Full-review R-03: a slow read that saw an old sample cannot overwrite a later read's result."""

    def setUp(self):
        self.now = 0.0
        self.cache = EstimateCache(5, clock=lambda: self.now)

    def query(self, during=None, count=1):
        """A read that sees `count` samples; with `during`, another read runs inside it and it ends at 2."""
        def run(resource, argument):
            if during:
                during()
                self.now = 2
            return estimate_row(count) if resource == 'api-execution-estimate.sql' else [estimate_row(count)]
        return run

    def later(self, read, shared=False):
        """Run `read` inside the first: at 0.3, or on the first read's clock reading."""
        def run():
            if not shared:
                self.now = 0.3
            read()
        return run

    def test_detail_first_then_a_list_page_that_finds_the_sample_removed(self):
        page = lambda: page_estimates([ITEM], self.query(count=0), CONFIG, self.cache)
        first = detail_estimate(ITEM, self.query(self.later(page)), CONFIG, self.cache)
        self.assertEqual(first['sample_count'], 1, 'the slow read returns what it saw')
        self.assertIsNone(self.cache.get(('7', ITEM['started_at'])), 'the later absence stays cached')
        self.now = 5.3
        self.assertIs(self.cache.get(('7', ITEM['started_at'])), MISSING)

    def test_list_first_then_a_detail_read_that_finds_the_sample_removed(self):
        detail = lambda: detail_estimate(ITEM, self.query(count=0), CONFIG, self.cache)
        first = page_estimates([ITEM], self.query(self.later(detail)), CONFIG, self.cache)
        self.assertEqual(first['7']['sample_count'], 1)
        self.assertIsNone(self.cache.get(('7', ITEM['started_at'])))

    def test_reads_on_one_clock_tick_keep_the_later_read_s_result(self):
        for outer, inner in ((detail_estimate, page_estimates), (page_estimates, detail_estimate)):
            self.now, self.cache = 0.0, EstimateCache(5, clock=lambda: self.now)
            items = lambda read: ITEM if read is detail_estimate else [ITEM]
            nested = lambda: inner(items(inner), self.query(count=0), CONFIG, self.cache)
            outer(items(outer), self.query(self.later(nested, shared=True)), CONFIG, self.cache)
            self.assertIsNone(self.cache.get(('7', ITEM['started_at'])), outer.__name__)
