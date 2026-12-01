"""Browser isolation for the unauthenticated loopback service; no SQL."""

from flask import request
from werkzeug.exceptions import Forbidden

from dashboard.api import is_api_request


# Fetch Metadata: other sites may link to a page, but may not embed, script or
# fetch it. Clients without these headers (tools, health checks) are unaffected.
# API and health routes accept only Sec-Fetch-Site same-origin, none (the user's
# own address bar or bookmark, kept by a redirect from a site opened that way) or
# no header; cross-site, same-site (another port of this host) and any other value
# get 403 before SQL in every mode, including a top-level navigation.
_API_SITES = (None, 'same-origin', 'none')


def _reject_cross_site():
    if request.routing_exception is not None:
        return
    site = request.headers.get('Sec-Fetch-Site')
    if is_api_request():
        if site not in _API_SITES:
            raise Forbidden()
        return
    if site != 'cross-site':
        return
    if (request.method in ('GET', 'HEAD') and request.headers.get('Sec-Fetch-Mode') == 'navigate'
            and request.headers.get('Sec-Fetch-Dest') == 'document'):
        return
    raise Forbidden()


def _isolation_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    # Native shells supply their strict policy; legacy pages keep framing only.
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers.setdefault('Content-Security-Policy', "frame-ancestors 'none'")
    return response


def register_browser_policy(app):
    app.before_request(_reject_cross_site)
    app.after_request(_isolation_headers)
