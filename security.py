"""CSRF, rate limiting, safe redirects, password rules."""
import hmac
import os
import secrets
import time
from urllib.parse import urlparse

from flask import abort, request, session

MIN_PASSWORD_LEN = 8
CSRF_SESSION_KEY = '_csrf_token'
CSRF_FORM_FIELD = 'csrf_token'
CSRF_HEADER = 'X-CSRFToken'

_rate_buckets = {}
_rate_tick = 0


def client_ip():
    if os.environ.get('BEHIND_PROXY', '1').lower() in ('1', 'true', 'yes'):
        forwarded = request.headers.get('X-Forwarded-For', '')
        if forwarded:
            return forwarded.split(',')[0].strip()
    return request.remote_addr or '0.0.0.0'


def generate_csrf_token():
    token = secrets.token_urlsafe(32)
    session[CSRF_SESSION_KEY] = token
    return token


def regenerate_session(user_id):
    """New session id after login to reduce session fixation risk."""
    session.clear()
    session['user_id'] = user_id
    generate_csrf_token()


def get_csrf_token():
    token = session.get(CSRF_SESSION_KEY)
    if not token:
        token = generate_csrf_token()
    return token


def validate_csrf():
    if request.method in ('GET', 'HEAD', 'OPTIONS', 'TRACE'):
        return
    token = request.headers.get(CSRF_HEADER) or request.form.get(CSRF_FORM_FIELD)
    expected = session.get(CSRF_SESSION_KEY)
    if not expected or not token or not hmac.compare_digest(str(token), str(expected)):
        abort(403)


def safe_redirect_target(url, default_endpoint='home'):
    from flask import url_for

    if not url:
        return url_for(default_endpoint)
    parsed = urlparse(url)
    if parsed.scheme or parsed.netloc:
        return url_for(default_endpoint)
    if not url.startswith('/'):
        return url_for(default_endpoint)
    return url


def validate_password(password):
    return bool(password) and len(password) >= MIN_PASSWORD_LEN


_IMAGE_EXT_ALIASES = {'jpeg': 'jpg'}


def _normalize_image_ext(ext):
    ext = (ext or '').lower()
    return _IMAGE_EXT_ALIASES.get(ext, ext)


def _sniff_image_kind(header):
    if header.startswith(b'\xff\xd8\xff'):
        return 'jpg'
    if header.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'png'
    if header.startswith(b'GIF87a') or header.startswith(b'GIF89a'):
        return 'gif'
    if len(header) >= 12 and header[:4] == b'RIFF' and header[8:12] == b'WEBP':
        return 'webp'
    return None


def validate_image_upload(storage, allowed_ext):
    """Check extension and magic bytes; return (ok, save_extension)."""
    if not storage or not storage.filename:
        return False, None
    raw_ext = storage.filename.rsplit('.', 1)[-1].lower() if '.' in storage.filename else ''
    ext = _normalize_image_ext(raw_ext)
    allowed = {_normalize_image_ext(e) for e in allowed_ext}
    if ext not in allowed:
        return False, None
    head = storage.stream.read(16)
    storage.stream.seek(0)
    kind = _sniff_image_kind(head)
    if not kind or kind not in allowed:
        return False, None
    return True, kind


def check_rate_limit(scope, max_attempts, window_seconds):
    global _rate_tick
    now = time.time()
    _rate_tick += 1
    if _rate_tick % 50 == 0:
        _prune_rate_buckets(now, window_seconds)

    key = f'{scope}:{client_ip()}'
    attempts = [t for t in _rate_buckets.get(key, []) if now - t < window_seconds]
    if len(attempts) >= max_attempts:
        return False
    attempts.append(now)
    _rate_buckets[key] = attempts
    return True


def _prune_rate_buckets(now, window_seconds):
    stale = []
    for key, attempts in _rate_buckets.items():
        fresh = [t for t in attempts if now - t < window_seconds]
        if fresh:
            _rate_buckets[key] = fresh
        else:
            stale.append(key)
    for key in stale:
        del _rate_buckets[key]


def build_security_headers(use_https):
    headers = {
        'X-Content-Type-Options': 'nosniff',
        'X-Frame-Options': 'SAMEORIGIN',
        'Referrer-Policy': 'strict-origin-when-cross-origin',
        'Permissions-Policy': 'camera=(), microphone=(), geolocation=()',
    }
    if use_https:
        headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    return headers
