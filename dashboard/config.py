# Enable or disable Flask debug mode
DEBUG = False

# Application timing/error events; Python logger levels apply process-wide.
LOG_LEVEL = 'INFO'

# Connection string to SSISDB
CONNECTION_STRING = {
                    "main": "DRIVER={ODBC Driver 17 for SQL Server};SERVER=localhost;DATABASE=SSISDB;UID=;PWD=",
                    }

# Accepted Host header names; ports are ignored. Any other name gets a 400, which
# blocks DNS rebinding against this unauthenticated loopback service. Must be a
# non-empty list: Flask treats None or [] as "allow every host". Add a name only
# for a reviewed proxy/hosting setup that actually serves it.
TRUSTED_HOSTS = ['localhost', '127.0.0.1']

# Positive driver-level timeouts in seconds; tune against the real test catalog.
DB_LOGIN_TIMEOUT_SECONDS = 10
DB_QUERY_TIMEOUT_SECONDS = 30

# NOW uses the request clock. Fixed dates accept an offset, or one unambiguous
# local time in DISPLAY_TIMEZONE. The API filters creation time, not historical status.
AS_OF_DATE = 'NOW'

# IANA timezone for API display buckets and legacy fixed-date input.
# Validated at startup; legacy SQL display formatting is unchanged.
DISPLAY_TIMEZONE = 'Europe/London'

# Local API policy; these flags do not introduce browser/SQL identity delegation.
API_EVENTS_ENABLED = False
API_VALUES_ENABLED = False
API_OVERRIDE_VALUES_ENABLED = False
# Opt-in History estimates for active executions on detail and list pages (UX batch C3/C4), cached per
# process by execution ID and start time for API_ESTIMATE_CACHE_SECONDS (1-3600).
API_ACTIVE_ESTIMATES_ENABLED = False
API_ESTIMATE_CACHE_SECONDS = 300
API_MAX_RANGE_HOURS = 744
API_MAX_TIMELINE_BUCKETS = 1000
API_READINESS_TIMEOUT_SECONDS = 2

# Live updates (Phase 5), off by default: one SSISDB change detector per application and the change
# stream GET /api/v1/changes (Server-Sent Events) for loopback peers. Served only when runserver.py
# starts the app (dashboard/wsgi.py never serves them); not for shared hosting.
LIVE_UPDATES_ENABLED = False
# Change detection interval: 1-300 seconds.
CHANGE_DETECTION_INTERVAL_SECONDS = 5
# Frames name execution IDs only with CHANGE_STREAM_NAMES_IDS. Streams per process 1-64, lifetime
# 10-3600 s, heartbeat 1-29 s (below the 30 s progress deadline) and shorter than the lifetime.
CHANGE_STREAM_NAMES_IDS = False
CHANGE_STREAM_MAX_STREAMS = 4
CHANGE_STREAM_LIFETIME_SECONDS = 300
CHANGE_STREAM_HEARTBEAT_SECONDS = 15

# Paging-cursor signing secret: None or at least 32 bytes (str or bytes), kept out
# of Git like CONNECTION_STRING. None uses a random key per process, so cursors
# fail across workers and after a restart. Set one shared value for multi-worker
# hosts, e.g. python -c "import secrets; print(secrets.token_hex(32))".
API_CURSOR_SECRET_KEY = None

# Time range to display. Data will be shown from AS_OF_DATE - HOUR_SPAN value to AS_OF_DATE.
HOUR_SPAN = 24

# Legacy pages only: the native pages and the API ignore these settings, and the legacy pages get no further
# updates.
# Show the legacy "Fork Me On GitHub" banner (originally for Azure hosting).
AZURE = False
# Google Analytics code for legacy page usage, or None.
GOOGLE_ANALYTICS = None
# How many recent executions the legacy lists show; API pages use their own 50/200 limits.
EXECUTION_COUNT = 1000
