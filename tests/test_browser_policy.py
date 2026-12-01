"""Cross-site rejection before SQL and browser isolation headers on every route kind."""

import unittest
from unittest.mock import Mock, patch

import pyodbc

from dashboard import create_app
from dashboard.frontend import NATIVE_CSP
from tests.fixtures import LegacyMonitorFixture


LOCAL = {'Host': 'localhost:5555'}
ISOLATION = {'X-Content-Type-Options': 'nosniff', 'X-Frame-Options': 'DENY',
             'Content-Security-Policy': "frame-ancestors 'none'"}
DATABASE_ROUTES = ('/api/v1/folders', '/api/v1/executions/42', '/api/v1/executions/42/events', '/readyz',
                   '/', '/execution/42', '/execution/42/values', '/history/F/project/P/status/all/package/A.dtsx')
OTHER_ROUTES = ('/api/v1/meta', '/healthz', '/app/', '/app/executions/42', '/static/css/main.css')


def cross_site(mode, dest):
    return {**LOCAL, 'Origin': 'https://attacker.example', 'Sec-Fetch-Site': 'cross-site',
            'Sec-Fetch-Mode': mode, 'Sec-Fetch-Dest': dest}


class BrowserPolicyTests(unittest.TestCase):
    def setUp(self):
        self.connect = self.enterContext(patch('pyodbc.connect', side_effect=AssertionError('No live database in tests')))
        self.monitor = self.enterContext(patch('dashboard.views.monitor', Mock(wraps=LegacyMonitorFixture)))
        self.app = create_app({'TESTING': True, 'API_EVENTS_ENABLED': True, 'API_VALUES_ENABLED': True})
        self.client = self.app.test_client()

    def assert_isolated(self, response, *, native=False):
        for name, value in ISOLATION.items():
            if native and name == 'Content-Security-Policy':
                value = NATIVE_CSP
            self.assertEqual(response.headers.get(name), value, name)

    def test_cross_site_subresources_and_frames_are_rejected_before_any_query(self):
        for mode, dest in (('no-cors', 'image'), ('no-cors', 'script'), ('cors', 'empty'),
                           ('navigate', 'iframe'), ('navigate', 'frame'), ('navigate', 'object'),
                           ('no-cors', 'embed')):
            for path in DATABASE_ROUTES + OTHER_ROUTES:
                for method in ('GET', 'HEAD'):
                    with self.subTest(mode=mode, dest=dest, path=path, method=method):
                        response = self.client.open(path, method=method, headers=cross_site(mode, dest))
                        self.assertEqual(response.status_code, 403)
                        self.assert_isolated(response)
                        if method == 'GET' and path.startswith('/api/v1'):
                            self.assertEqual(response.json['code'], 'forbidden')
                        response.close()
        self.connect.assert_not_called()
        self.monitor.assert_not_called()

    def test_cross_site_top_level_navigation_still_opens_pages(self):
        # Native shells share this rule; their 200 needs a build, so the legacy pages stand in here.
        for path in ('/', '/execution/42'):
            for method in ('GET', 'HEAD'):
                with self.subTest(path=path, method=method):
                    response = self.client.open(path, method=method, headers=cross_site('navigate', 'document'))
                    self.assertEqual(response.status_code, 200)
                    self.assert_isolated(response)
                    response.close()

    def test_api_and_health_routes_refuse_other_sites_and_ports_in_every_mode_before_any_query(self):
        for site in ('cross-site', 'same-site', 'Same-Origin', 'future-value', ''):
            for mode, dest in (('navigate', 'document'), ('cors', 'empty'), ('no-cors', 'image'),
                               ('navigate', 'iframe'), ('no-cors', 'script')):
                for path in ('/api/v1/meta', '/api/v1/folders', '/api/v1/executions/42', '/healthz', '/readyz'):
                    for method in ('GET', 'HEAD', 'OPTIONS'):
                        headers = {**LOCAL, 'Sec-Fetch-Site': site, 'Sec-Fetch-Mode': mode, 'Sec-Fetch-Dest': dest}
                        with self.subTest(site=site, mode=mode, dest=dest, path=path, method=method):
                            response = self.client.open(path, method=method, headers=headers)
                            self.assertEqual(response.status_code, 403)
                            self.assert_isolated(response)
                            if method == 'GET' and path != '/readyz':
                                self.assertEqual(response.json['code'], 'forbidden')
                            response.close()
        self.connect.assert_not_called()

    def test_same_origin_direct_and_tool_requests_are_allowed_and_same_site_opens_pages(self):
        for site in ('same-origin', 'same-site', 'none', None):
            for mode, dest in (('cors', 'empty'), ('no-cors', 'image'), ('navigate', 'iframe'), ('navigate', 'document')):
                headers = {**LOCAL, 'Sec-Fetch-Mode': mode, 'Sec-Fetch-Dest': dest}
                if site is not None:
                    headers['Sec-Fetch-Site'] = site
                for path in ('/api/v1/meta', '/healthz', '/readyz', '/', '/static/css/main.css'):
                    api = path.startswith('/api/') or path in ('/healthz', '/readyz')
                    # /readyz passes the policy and reaches the database, which these tests replace with a failure.
                    allowed = 500 if path == '/readyz' else 200
                    for method in ('GET', 'HEAD', 'OPTIONS'):
                        with self.subTest(site=site, mode=mode, dest=dest, path=path, method=method):
                            before = self.connect.call_count
                            response = self.client.open(path, method=method, headers=headers)
                            refused = api and site == 'same-site'
                            if method == 'GET':
                                self.assertEqual(response.status_code, 403 if refused else allowed)
                            else:
                                self.assertEqual(response.status_code == 403, refused)
                            # Only readiness GET (and HEAD, served by the GET view) reaches the database once past the policy.
                            self.assertEqual(self.connect.call_count - before,
                                             int(path == '/readyz' and method in ('GET', 'HEAD') and not refused))
                            response.close()

    def test_route_host_and_method_errors_keep_their_status_for_cross_site_requests(self):
        headers = cross_site('cors', 'empty')
        for path, method, request_headers, status in (
            ('/api/v1/meta', 'POST', headers, 405),
            ('/api/v1/unknown', 'GET', headers, 404),
            ('/unknown', 'GET', headers, 404),
            ('/api/v1/meta', 'GET', {**headers, 'Host': 'attacker.example'}, 400),
            ('/', 'GET', {**headers, 'Host': 'attacker.example'}, 400),
        ):
            with self.subTest(path=path, method=method, status=status):
                response = self.client.open(path, method=method, headers=request_headers)
                self.assertEqual(response.status_code, status)
                self.assert_isolated(response)
                response.close()
        self.connect.assert_not_called()
        self.monitor.assert_not_called()

    def test_success_error_shell_and_static_responses_carry_isolation_headers(self):
        self.connect.side_effect = pyodbc.Error('08001', 'private-diagnostic-canary')
        for path, status in (('/api/v1/meta', 200), ('/', 200), ('/static/css/main.css', 200),
                             ('/api/v1/folders', 503), ('/execution/0', 400), ('/api/v1/executions/0', 400),
                             ('/app/', None), ('/app/executions/0', 400)):
            with self.subTest(path=path):
                response = self.client.get(path, headers=LOCAL)
                if status is not None:
                    self.assertEqual(response.status_code, status)
                self.assert_isolated(response, native=path == '/app/' and response.status_code == 200)
                response.close()
