"""
Networking Layer — Fetches resources from URLs.

Supports http://, https://, file://, and data: protocols.
Uses Python's built-in urllib — no external dependencies.
"""

import urllib.request
import urllib.parse
import urllib.error
import os
import base64
from collections import OrderedDict


class Response:
    """Represents an HTTP response."""

    def __init__(self, url, status, content_type, body, headers=None):
        self.url = url
        self.status = status
        self.content_type = content_type
        self.body = body  # bytes
        self.headers = headers or {}

    @property
    def text(self):
        """Decode body as text."""
        # Try to detect encoding from content-type
        encoding = 'utf-8'
        if self.content_type:
            for part in self.content_type.split(';'):
                part = part.strip()
                if part.startswith('charset='):
                    encoding = part.split('=', 1)[1].strip().strip('"\'')
                    break
        try:
            return self.body.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            return self.body.decode('utf-8', errors='replace')

    @property
    def ok(self):
        return 200 <= self.status < 400


class ResourceCache:
    """Simple LRU cache for fetched resources."""

    def __init__(self, max_size=100):
        self.max_size = max_size
        self._cache = OrderedDict()

    def get(self, url):
        if url in self._cache:
            self._cache.move_to_end(url)
            return self._cache[url]
        return None

    def put(self, url, response):
        self._cache[url] = response
        if len(self._cache) > self.max_size:
            self._cache.popitem(last=False)

    def clear(self):
        self._cache.clear()


# Global cache instance
_cache = ResourceCache()


def resolve_url(base_url, relative_url):
    """Resolve a relative URL against a base URL."""
    if not relative_url:
        return base_url

    # Already absolute
    if relative_url.startswith(('http://', 'https://', 'file://', 'data:')):
        return relative_url

    return urllib.parse.urljoin(base_url, relative_url)


def fetch(url, use_cache=True, timeout=10):
    """
    Fetch a resource from a URL.
    
    Supports: http://, https://, file://, data:
    Returns: Response object
    """
    if use_cache:
        cached = _cache.get(url)
        if cached is not None:
            return cached

    try:
        response = _fetch_internal(url, timeout)
    except Exception as e:
        # Return an error response
        error_html = _make_error_page(url, str(e))
        return Response(
            url=url,
            status=0,
            content_type='text/html',
            body=error_html.encode('utf-8')
        )

    if use_cache and response.ok:
        _cache.put(url, response)

    return response


def _fetch_internal(url, timeout):
    """Internal fetch dispatcher."""
    parsed = urllib.parse.urlparse(url)

    if parsed.scheme == 'data':
        return _fetch_data_url(url)
    elif parsed.scheme == 'file':
        return _fetch_file(parsed)
    elif parsed.scheme in ('http', 'https'):
        return _fetch_http(url, timeout)
    else:
        raise ValueError(f"Unsupported protocol: {parsed.scheme}")


def _fetch_http(url, timeout):
    """Fetch via HTTP/HTTPS."""
    import ssl

    request = urllib.request.Request(
        url,
        headers={
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
                          'AppleWebKit/537.36 (KHTML, like Gecko) '
                          'ScratchBrowser/1.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'identity',
            'Connection': 'close',
        }
    )

    def _do_request(ctx=None):
        """Attempt the request, optionally with a custom SSL context."""
        try:
            if ctx:
                resp = urllib.request.urlopen(request, timeout=timeout, context=ctx)
            else:
                resp = urllib.request.urlopen(request, timeout=timeout)
            body = resp.read()
            content_type = resp.headers.get('Content-Type', 'text/html')
            final_url = resp.geturl()
            headers = {}
            for key in resp.headers:
                headers[key.lower()] = resp.headers[key]
            return Response(
                url=final_url,
                status=resp.status,
                content_type=content_type,
                body=body,
                headers=headers
            )
        except urllib.error.HTTPError as e:
            # HTTP errors (403, 404, 500, etc.) — return the error body
            body = e.read()
            content_type = e.headers.get('Content-Type', 'text/html') if e.headers else 'text/html'
            return Response(
                url=url,
                status=e.code,
                content_type=content_type,
                body=body,
                headers={}
            )

    try:
        return _do_request()
    except urllib.error.URLError as e:
        # Retry with unverified SSL if certificate error
        err_str = str(e).lower()
        if 'ssl' in err_str or 'certificate' in err_str or 'handshake' in err_str:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            return _do_request(ctx)
        raise


def _fetch_file(parsed):
    """Fetch a local file."""
    path = urllib.parse.unquote(parsed.path)

    if not os.path.exists(path):
        raise FileNotFoundError(f"File not found: {path}")

    with open(path, 'rb') as f:
        body = f.read()

    # Guess content type from extension
    ext = os.path.splitext(path)[1].lower()
    content_types = {
        '.html': 'text/html',
        '.htm': 'text/html',
        '.css': 'text/css',
        '.js': 'text/javascript',
        '.json': 'application/json',
        '.png': 'image/png',
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.gif': 'image/gif',
        '.svg': 'image/svg+xml',
        '.ico': 'image/x-icon',
        '.txt': 'text/plain',
    }
    content_type = content_types.get(ext, 'application/octet-stream')

    return Response(
        url=f"file://{path}",
        status=200,
        content_type=content_type,
        body=body
    )


def _fetch_data_url(url):
    """Parse a data: URL."""
    # data:[<mediatype>][;base64],<data>
    _, rest = url.split(':', 1)

    if ',' not in rest:
        raise ValueError("Invalid data: URL")

    header, data = rest.split(',', 1)
    is_base64 = header.endswith(';base64')

    if is_base64:
        content_type = header[:-7] or 'text/plain'
        body = base64.b64decode(data)
    else:
        content_type = header or 'text/plain'
        body = urllib.parse.unquote(data).encode('utf-8')

    return Response(
        url=url,
        status=200,
        content_type=content_type,
        body=body
    )


def _make_error_page(url, error_message):
    """Generate an HTML error page."""
    return f"""<!DOCTYPE html>
<html>
<head><title>Error</title></head>
<body style="font-family: sans-serif; padding: 40px; background: #1a1a2e; color: #e0e0e0;">
    <h1 style="color: #e74c3c;">⚠ Unable to Load Page</h1>
    <p style="color: #aaa;">Could not load: <code>{url}</code></p>
    <p style="color: #e74c3c; background: #2a1a1e; padding: 15px; border-radius: 8px; 
       border-left: 4px solid #e74c3c; font-family: monospace;">{error_message}</p>
    <hr style="border-color: #333;">
    <p style="color: #666; font-size: 14px;">Scratch Browser Engine v1.0</p>
</body>
</html>"""


def clear_cache():
    """Clear the resource cache."""
    _cache.clear()
