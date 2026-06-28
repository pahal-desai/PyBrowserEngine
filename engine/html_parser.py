"""
HTML Parser — Tokenizes and parses HTML into a DOM tree.

This is a hand-written recursive descent parser. It handles:
- Start tags, end tags, self-closing tags
- Attributes (quoted, unquoted, boolean)
- Character entities (&amp; &#123; &#x1F; etc.)
- Void elements (auto-close)
- Implicit closing (e.g., <p> inside <p>)
- Error recovery for malformed HTML
- <style> block extraction
- <title> extraction
"""

from engine.dom import Document, Element, Text, Comment


# Character entities
CHAR_ENTITIES = {
    'amp': '&', 'lt': '<', 'gt': '>', 'quot': '"', 'apos': "'",
    'nbsp': '\u00a0', 'copy': '©', 'reg': '®', 'trade': '™',
    'ndash': '–', 'mdash': '—', 'lsquo': '\u2018', 'rsquo': '\u2019',
    'ldquo': '\u201c', 'rdquo': '\u201d', 'bull': '•', 'hellip': '…',
    'prime': '′', 'Prime': '″', 'laquo': '«', 'raquo': '»',
    'larr': '←', 'rarr': '→', 'uarr': '↑', 'darr': '↓',
    'hearts': '♥', 'diams': '♦', 'clubs': '♣', 'spades': '♠',
    'euro': '€', 'pound': '£', 'yen': '¥', 'cent': '¢',
    'deg': '°', 'para': '¶', 'sect': '§', 'micro': 'µ',
    'middot': '·', 'frac12': '½', 'frac14': '¼', 'frac34': '¾',
    'times': '×', 'divide': '÷', 'plusmn': '±', 'infin': '∞',
    'ne': '≠', 'le': '≤', 'ge': '≥', 'sum': '∑', 'prod': '∏',
    'radic': '√', 'alpha': 'α', 'beta': 'β', 'gamma': 'γ',
    'delta': 'δ', 'epsilon': 'ε', 'pi': 'π', 'sigma': 'σ',
    'omega': 'ω', 'theta': 'θ', 'lambda': 'λ', 'mu': 'μ',
}

# Tags that auto-close certain ancestors
# e.g., <p> auto-closes an open <p>
AUTO_CLOSE_MAP = {
    'p': {'p'},
    'li': {'li'},
    'dt': {'dt', 'dd'},
    'dd': {'dt', 'dd'},
    'tr': {'tr'},
    'td': {'td', 'th'},
    'th': {'td', 'th'},
    'option': {'option'},
    'optgroup': {'optgroup'},
    'thead': {'tbody', 'tfoot'},
    'tbody': {'thead', 'tfoot'},
    'tfoot': {'thead', 'tbody'},
}

# Raw text elements — content is not parsed as HTML
RAW_TEXT_ELEMENTS = {'script', 'style', 'textarea', 'title'}


class HTMLParser:
    """
    Parses an HTML string into a DOM tree.
    
    Usage:
        parser = HTMLParser()
        document = parser.parse(html_string)
    """

    def __init__(self):
        self.source = ''
        self.pos = 0
        self.document = None

    def parse(self, html):
        """Parse an HTML string and return a Document node."""
        self.source = html
        self.pos = 0
        self.document = Document()

        # Parse all nodes at the top level
        self._parse_nodes(self.document)

        # Ensure we have html/head/body structure
        self._ensure_structure()

        return self.document

    def _ensure_structure(self):
        """Ensure the document has <html><head>...</head><body>...</body></html>."""
        # Find or create <html>
        html_el = None
        for child in self.document.children:
            if isinstance(child, Element) and child.tag_name == 'html':
                html_el = child
                break

        if html_el is None:
            # Wrap all children in <html><body>
            html_el = Element('html')
            body_el = Element('body')
            for child in list(self.document.children):
                self.document.remove_child(child)
                body_el.append_child(child)
            html_el.append_child(body_el)
            self.document.append_child(html_el)

        # Ensure <head> exists
        has_head = any(
            isinstance(c, Element) and c.tag_name == 'head'
            for c in html_el.children
        )
        if not has_head:
            head_el = Element('head')
            if html_el.children:
                html_el.children.insert(0, head_el)
                head_el.parent = html_el
            else:
                html_el.append_child(head_el)

        # Ensure <body> exists
        has_body = any(
            isinstance(c, Element) and c.tag_name == 'body'
            for c in html_el.children
        )
        if not has_body:
            body_el = Element('body')
            html_el.append_child(body_el)

    def _eof(self):
        return self.pos >= len(self.source)

    def _peek(self, offset=0):
        idx = self.pos + offset
        return self.source[idx] if idx < len(self.source) else ''

    def _advance(self, count=1):
        result = self.source[self.pos:self.pos + count]
        self.pos += count
        return result

    def _starts_with(self, text):
        return self.source[self.pos:self.pos + len(text)] == text

    def _skip_whitespace(self):
        while not self._eof() and self.source[self.pos] in ' \t\n\r\f':
            self.pos += 1

    def _parse_nodes(self, parent):
        """Parse child nodes and append them to parent."""
        while not self._eof():
            # Check for end tag (stop parsing children)
            if self._starts_with('</'):
                break

            node = self._parse_node()
            if node is not None:
                parent.append_child(node)

    def _parse_node(self):
        """Parse a single node (element, text, or comment)."""
        if self._starts_with('<!--'):
            return self._parse_comment()
        elif self._starts_with('<!'):
            return self._parse_doctype()
        elif self._starts_with('<'):
            return self._parse_element()
        else:
            return self._parse_text()

    def _parse_comment(self):
        """Parse <!-- ... -->"""
        self._advance(4)  # skip <!--
        start = self.pos
        while not self._eof() and not self._starts_with('-->'):
            self.pos += 1
        data = self.source[start:self.pos]
        if self._starts_with('-->'):
            self._advance(3)
        return Comment(data)

    def _parse_doctype(self):
        """Parse <!DOCTYPE ...> — just skip it."""
        self._advance(2)  # skip <!
        while not self._eof() and self._peek() != '>':
            self.pos += 1
        if not self._eof():
            self._advance(1)  # skip >
        return None

    def _parse_text(self):
        """Parse a text node — everything until < is encountered."""
        start = self.pos
        while not self._eof() and self._peek() != '<':
            self.pos += 1
        raw = self.source[start:self.pos]
        text = self._decode_entities(raw)
        if text:
            return Text(text)
        return None

    def _parse_raw_text(self, tag_name):
        """Parse raw text content for <script>, <style>, etc."""
        start = self.pos
        end_tag = f'</{tag_name}'
        while not self._eof():
            if self._starts_with(end_tag) or self._starts_with(end_tag.upper()):
                # Check it's actually a closing tag
                peek_pos = self.pos + len(end_tag)
                if peek_pos < len(self.source) and self.source[peek_pos] in '> \t\n\r':
                    break
            self.pos += 1
        return self.source[start:self.pos]

    def _parse_element(self):
        """Parse an HTML element: <tag attrs>children</tag>"""
        self._advance(1)  # skip <

        # Check for stray < at end of file
        if self._eof():
            return Text('<')

        # Parse tag name
        tag_name = self._parse_tag_name()
        if not tag_name:
            # Not a valid tag, treat < as text
            return Text('<')

        # Parse attributes
        attributes = self._parse_attributes()

        # Check for self-closing />
        self._skip_whitespace()
        self_closing = False
        if self._starts_with('/>'):
            self._advance(2)
            self_closing = True
        elif self._starts_with('>'):
            self._advance(1)
        else:
            # Skip to > (error recovery)
            while not self._eof() and self._peek() != '>':
                self.pos += 1
            if not self._eof():
                self._advance(1)

        element = Element(tag_name, attributes)

        # Void elements never have children
        if element.is_void or self_closing:
            return element

        # Raw text elements (script, style, textarea, title)
        if tag_name in RAW_TEXT_ELEMENTS:
            raw_text = self._parse_raw_text(tag_name)
            if raw_text:
                element.append_child(Text(raw_text))
            # Consume the end tag
            self._consume_end_tag(tag_name)
            return element

        # Parse children
        self._parse_children(element)

        # Consume the end tag if present
        if self._starts_with('</'):
            self._consume_end_tag(tag_name)

        return element

    def _parse_children(self, parent):
        """Parse child nodes for an element, handling auto-closing."""
        while not self._eof():
            # Check for end tag
            if self._starts_with('</'):
                # Check if it's our end tag
                saved_pos = self.pos
                self._advance(2)
                end_tag = self._parse_tag_name()
                self.pos = saved_pos  # restore

                if end_tag and end_tag == parent.tag_name:
                    break
                elif end_tag:
                    # End tag for an ancestor — stop parsing children
                    # (the ancestor's parser will consume it)
                    ancestor = parent.parent
                    while ancestor:
                        if isinstance(ancestor, Element) and ancestor.tag_name == end_tag:
                            return
                        ancestor = ancestor.parent
                    # No matching ancestor found — skip this stray end tag
                    self._consume_end_tag(end_tag)
                    continue

            # Check for auto-closing
            if self._starts_with('<') and not self._starts_with('<!') and not self._starts_with('</'):
                # Peek at the upcoming tag name
                saved_pos = self.pos
                self._advance(1)
                next_tag = self._parse_tag_name()
                self.pos = saved_pos

                if next_tag and next_tag in AUTO_CLOSE_MAP:
                    closers = AUTO_CLOSE_MAP[next_tag]
                    if parent.tag_name in closers:
                        # Auto-close: stop parsing children for this element
                        break

            node = self._parse_node()
            if node is not None:
                parent.append_child(node)

    def _parse_tag_name(self):
        """Parse a tag name (letters, digits, hyphens)."""
        start = self.pos
        while not self._eof() and (self._peek().isalnum() or self._peek() in '-_'):
            self.pos += 1
        name = self.source[start:self.pos]
        return name.lower() if name else ''

    def _parse_attributes(self):
        """Parse element attributes: key="value" key='value' key=value key"""
        attributes = {}

        while not self._eof():
            self._skip_whitespace()

            if self._peek() in ('>', '/') or self._eof():
                break

            # Parse attribute name
            name = self._parse_attribute_name()
            if not name:
                # Skip unknown character
                self._advance(1)
                continue

            self._skip_whitespace()

            # Check for = sign
            if self._peek() == '=':
                self._advance(1)  # skip =
                self._skip_whitespace()
                value = self._parse_attribute_value()
                attributes[name] = value
            else:
                # Boolean attribute (e.g., "disabled", "checked")
                attributes[name] = True

        return attributes

    def _parse_attribute_name(self):
        """Parse an attribute name."""
        start = self.pos
        while not self._eof() and self._peek() not in ' \t\n\r\f=>/':
            self.pos += 1
        return self.source[start:self.pos].lower()

    def _parse_attribute_value(self):
        """Parse an attribute value (quoted or unquoted)."""
        if self._peek() == '"':
            return self._parse_quoted_value('"')
        elif self._peek() == "'":
            return self._parse_quoted_value("'")
        else:
            return self._parse_unquoted_value()

    def _parse_quoted_value(self, quote):
        """Parse a quoted attribute value."""
        self._advance(1)  # skip opening quote
        start = self.pos
        while not self._eof() and self._peek() != quote:
            self.pos += 1
        value = self.source[start:self.pos]
        if not self._eof():
            self._advance(1)  # skip closing quote
        return self._decode_entities(value)

    def _parse_unquoted_value(self):
        """Parse an unquoted attribute value."""
        start = self.pos
        while not self._eof() and self._peek() not in ' \t\n\r\f>':
            self.pos += 1
        return self._decode_entities(self.source[start:self.pos])

    def _consume_end_tag(self, expected_tag=''):
        """Consume a closing tag </tagname>."""
        if not self._starts_with('</'):
            return
        self._advance(2)  # skip </
        self._parse_tag_name()  # skip tag name
        self._skip_whitespace()
        if not self._eof() and self._peek() == '>':
            self._advance(1)

    def _decode_entities(self, text):
        """Decode HTML character entities in text."""
        if '&' not in text:
            return text

        result = []
        i = 0
        while i < len(text):
            if text[i] == '&':
                # Try to parse entity
                end = text.find(';', i + 1)
                if end != -1 and end - i < 12:
                    entity = text[i + 1:end]
                    decoded = self._decode_entity(entity)
                    if decoded is not None:
                        result.append(decoded)
                        i = end + 1
                        continue
                result.append('&')
                i += 1
            else:
                result.append(text[i])
                i += 1
        return ''.join(result)

    def _decode_entity(self, entity):
        """Decode a single HTML entity (without & and ;)."""
        if entity.startswith('#x') or entity.startswith('#X'):
            # Hex numeric entity
            try:
                return chr(int(entity[2:], 16))
            except (ValueError, OverflowError):
                return None
        elif entity.startswith('#'):
            # Decimal numeric entity
            try:
                return chr(int(entity[1:]))
            except (ValueError, OverflowError):
                return None
        else:
            # Named entity
            return CHAR_ENTITIES.get(entity)


def parse_html(html):
    """
    Parse an HTML string and return a Document node.
    
    This is the main entry point for the HTML parser.
    
    Usage:
        doc = parse_html('<html><body><h1>Hello</h1></body></html>')
        print(doc.title)
        print(doc.body)
    """
    parser = HTMLParser()
    return parser.parse(html)
