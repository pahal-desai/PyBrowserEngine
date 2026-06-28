"""
Tab — Manages the state and rendering pipeline for a single browser tab.

Each tab holds:
- URL and navigation history
- The rendering pipeline (fetch → parse → style → layout → paint)
- Scroll position
- Page title
- Cached paint commands
"""

import threading
from engine.networking import fetch, resolve_url
from engine.html_parser import parse_html
from engine.css_parser import parse_css
from engine.style import build_style_tree
from engine.layout import build_layout_tree
from engine.paint import paint
from engine.dom import Element, Text


# ═══════════════════════════════════════════════════════════════════════
# Welcome Page HTML
# ═══════════════════════════════════════════════════════════════════════

WELCOME_HTML = """<!DOCTYPE html>
<html>
<head>
    <title>Scratch Browser</title>
    <style>
        body {
            font-family: sans-serif;
            background-color: #0d1117;
            color: #e6edf3;
            margin: 0;
            padding: 40px;
        }
        .hero {
            text-align: center;
            padding: 60px 20px;
        }
        h1 {
            font-size: 48px;
            color: #58a6ff;
            margin-bottom: 10px;
        }
        .subtitle {
            font-size: 20px;
            color: #8b949e;
            margin-bottom: 40px;
        }
        .features {
            max-width: 600px;
            margin: 0 auto;
            padding: 30px;
            background-color: #161b22;
            border: 1px solid #30363d;
        }
        .features h2 {
            color: #58a6ff;
            font-size: 22px;
            margin-bottom: 20px;
        }
        .feature-item {
            padding: 12px 0;
            color: #c9d1d9;
            font-size: 16px;
        }
        .links {
            text-align: center;
            margin-top: 40px;
        }
        .links a {
            color: #58a6ff;
            font-size: 18px;
            margin: 0 15px;
        }
        .engine-info {
            text-align: center;
            margin-top: 50px;
            color: #484f58;
            font-size: 13px;
        }
        hr {
            border-color: #30363d;
            margin: 20px 0;
        }
        .try-heading {
            text-align: center;
            color: #8b949e;
            margin-top: 40px;
            font-size: 18px;
        }
    </style>
</head>
<body>
    <div class="hero">
        <h1>Scratch Browser</h1>
        <p class="subtitle">A browser engine built entirely from scratch</p>
    </div>
    
    <div class="features">
        <h2>Engine Features</h2>
        <div class="feature-item">&#x2713; Hand-written HTML parser with error recovery</div>
        <div class="feature-item">&#x2713; CSS parser with selectors and specificity</div>
        <div class="feature-item">&#x2713; Style resolution with cascade and inheritance</div>
        <div class="feature-item">&#x2713; Block and inline layout engine</div>
        <div class="feature-item">&#x2713; Text rendering with word wrapping</div>
        <div class="feature-item">&#x2713; Clickable links with navigation</div>
        <div class="feature-item">&#x2713; Tabbed browsing interface</div>
    </div>

    <p class="try-heading">Try visiting a page:</p>
    <div class="links">
        <a href="http://info.cern.ch">The First Website</a>
        <a href="http://example.com">Example.com</a>
    </div>

    <hr>
    <p class="engine-info">Scratch Browser Engine v1.0 — Built from scratch in Python. No WebView, no Chromium, no shortcuts.</p>
</body>
</html>"""


class Tab:
    """
    Represents a single browser tab.
    
    Manages the full rendering pipeline and navigation state.
    """

    def __init__(self, url=None):
        # Navigation
        self.url = url or 'scratch://home'
        self.history = []        # back history
        self.forward_stack = []  # forward history
        self.title = 'New Tab'

        # Rendering state
        self.document = None
        self.styled_tree = None
        self.layout_tree = None
        self.paint_commands = []
        self.clickable_regions = []

        # Scroll
        self.scroll_y = 0.0
        self.content_height = 0.0
        self.viewport_width = 800
        self.viewport_height = 600

        # Loading state
        self.is_loading = False
        self.error = None

        # Source
        self.source_html = ''

    def navigate(self, url, add_to_history=True):
        """Navigate to a URL."""
        if add_to_history and self.url and self.url != url:
            self.history.append(self.url)
            self.forward_stack.clear()

        self.url = url
        self.scroll_y = 0
        self.error = None

    def go_back(self):
        """Navigate back in history."""
        if not self.history:
            return False
        self.forward_stack.append(self.url)
        url = self.history.pop()
        self.navigate(url, add_to_history=False)
        return True

    def go_forward(self):
        """Navigate forward in history."""
        if not self.forward_stack:
            return False
        self.history.append(self.url)
        url = self.forward_stack.pop()
        self.navigate(url, add_to_history=False)
        return True

    @property
    def can_go_back(self):
        return len(self.history) > 0

    @property
    def can_go_forward(self):
        return len(self.forward_stack) > 0

    def load(self, viewport_width=800, viewport_height=600):
        """
        Run the full rendering pipeline:
        fetch → parse HTML → parse CSS → style → layout → paint
        """
        self.viewport_width = viewport_width
        self.viewport_height = viewport_height
        self.is_loading = True
        self.error = None

        try:
            # 1. Fetch
            html = self._fetch_page()
            self.source_html = html

            # 2. Parse HTML → DOM
            self.document = parse_html(html)

            # 3. Extract and parse CSS from <style> blocks
            stylesheets = self._extract_stylesheets()

            # 4. Style resolution → StyledNode tree
            self.styled_tree = build_style_tree(self.document, stylesheets)

            # 5. Layout → LayoutBox tree with computed positions
            self.layout_tree = build_layout_tree(
                self.styled_tree, viewport_width, viewport_height
            )

            # 6. Paint → list of draw commands
            self.paint_commands, self.clickable_regions = paint(self.layout_tree)

            # 7. Compute content height for scrolling
            self._compute_content_height()

            # 8. Get title
            self.title = self.document.title or self._title_from_url()

        except Exception as e:
            self.error = str(e)
            self.title = 'Error'
            import traceback
            traceback.print_exc()
        finally:
            self.is_loading = False

    def _fetch_page(self):
        """Fetch the page HTML."""
        if self.url == 'scratch://home':
            return WELCOME_HTML

        if self.url.startswith('view-source:'):
            actual_url = self.url[len('view-source:'):]
            response = fetch(actual_url)
            # Wrap source in <pre> for display
            import html as html_mod
            escaped = html_mod.escape(response.text)
            return f"""<!DOCTYPE html>
<html><head><title>Source: {actual_url}</title>
<style>
body {{ background: #0d1117; color: #c9d1d9; margin: 0; padding: 20px; font-family: monospace; }}
h1 {{ color: #58a6ff; font-size: 16px; margin-bottom: 20px; }}
pre {{ white-space: pre; font-size: 13px; line-height: 1.5; }}
</style></head>
<body><h1>Source: {actual_url}</h1><pre>{escaped}</pre></body></html>"""

        response = fetch(self.url)
        if response.ok:
            return response.text
        else:
            return response.text  # Error pages are also HTML

    def _extract_stylesheets(self):
        """Extract CSS from <style> elements in the document."""
        stylesheets = []

        if self.document is None:
            return stylesheets

        for element in self.document.walk_elements():
            if element.tag_name == 'style':
                css_text = element.get_text_content()
                if css_text:
                    stylesheet = parse_css(css_text)
                    stylesheets.append(stylesheet)

            # Also handle <link rel="stylesheet"> (basic support)
            elif element.tag_name == 'link':
                rel = element.attributes.get('rel', '')
                href = element.attributes.get('href', '')
                if 'stylesheet' in rel.lower() and href:
                    abs_url = resolve_url(self.url, href)
                    try:
                        response = fetch(abs_url)
                        if response.ok:
                            stylesheet = parse_css(response.text)
                            stylesheets.append(stylesheet)
                    except Exception:
                        pass

        return stylesheets

    def _compute_content_height(self):
        """Compute the total content height for scrolling."""
        if self.layout_tree:
            mb = self.layout_tree.dimensions.margin_box
            self.content_height = mb.bottom
        else:
            self.content_height = 0

    def _title_from_url(self):
        """Generate a title from the URL."""
        if not self.url:
            return 'New Tab'
        try:
            from urllib.parse import urlparse
            parsed = urlparse(self.url)
            return parsed.hostname or self.url[:50]
        except Exception:
            return self.url[:50]

    def scroll(self, delta_y):
        """Scroll the page by delta_y pixels."""
        max_scroll = max(0, self.content_height - self.viewport_height)
        self.scroll_y = max(0, min(max_scroll, self.scroll_y + delta_y))

    def get_link_at(self, x, y):
        """Get the href of a link at the given canvas coordinates."""
        # Translate to document coordinates
        doc_y = y + self.scroll_y

        for region in self.clickable_regions:
            if region.contains(x, doc_y):
                return region.href

        return None

    def resolve_link(self, href):
        """Resolve a relative link against the current URL."""
        if not href:
            return None
        if href.startswith(('http://', 'https://', 'file://', 'data:', 'scratch://')):
            return href
        return resolve_url(self.url, href)
