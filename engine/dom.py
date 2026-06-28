"""
DOM (Document Object Model) — The core data structure of the browser engine.

Every parsed HTML document becomes a tree of Node objects. This module defines
the node types and provides tree traversal utilities.
"""


class Node:
    """Base class for all DOM nodes."""

    def __init__(self):
        self.children = []
        self.parent = None

    def append_child(self, child):
        """Add a child node to this node."""
        child.parent = self
        self.children.append(child)
        return child

    def remove_child(self, child):
        """Remove a child node."""
        self.children.remove(child)
        child.parent = None

    def insert_before(self, new_child, reference_child):
        """Insert new_child before reference_child."""
        idx = self.children.index(reference_child)
        new_child.parent = self
        self.children.insert(idx, new_child)

    @property
    def first_child(self):
        return self.children[0] if self.children else None

    @property
    def last_child(self):
        return self.children[-1] if self.children else None

    @property
    def next_sibling(self):
        if self.parent is None:
            return None
        siblings = self.parent.children
        idx = siblings.index(self)
        return siblings[idx + 1] if idx + 1 < len(siblings) else None

    @property
    def previous_sibling(self):
        if self.parent is None:
            return None
        siblings = self.parent.children
        idx = siblings.index(self)
        return siblings[idx - 1] if idx > 0 else None

    def walk(self):
        """Depth-first traversal yielding all descendant nodes including self."""
        yield self
        for child in self.children:
            yield from child.walk()

    def walk_elements(self):
        """Depth-first traversal yielding only Element nodes."""
        for node in self.walk():
            if isinstance(node, Element):
                yield node

    def get_text_content(self):
        """Get all text content within this node and its descendants."""
        parts = []
        for node in self.walk():
            if isinstance(node, Text):
                parts.append(node.data)
        return ''.join(parts)

    def __repr__(self):
        return f"<{self.__class__.__name__}>"


class Document(Node):
    """Root node of the DOM tree. Represents the entire document."""

    def __init__(self):
        super().__init__()
        self.doctype = None

    @property
    def body(self):
        """Find the <body> element."""
        for node in self.walk_elements():
            if node.tag_name == 'body':
                return node
        return None

    @property
    def head(self):
        """Find the <head> element."""
        for node in self.walk_elements():
            if node.tag_name == 'head':
                return node
        return None

    @property
    def title(self):
        """Get the document title from <title> element."""
        for node in self.walk_elements():
            if node.tag_name == 'title':
                return node.get_text_content().strip()
        return ''

    def get_element_by_id(self, id_value):
        """Find an element by its id attribute."""
        for node in self.walk_elements():
            if node.attributes.get('id') == id_value:
                return node
        return None

    def get_elements_by_tag(self, tag_name):
        """Find all elements with the given tag name."""
        tag_name = tag_name.lower()
        return [n for n in self.walk_elements() if n.tag_name == tag_name]

    def get_elements_by_class(self, class_name):
        """Find all elements with the given class."""
        return [n for n in self.walk_elements() if class_name in n.class_list]

    def __repr__(self):
        return "<Document>"


class Element(Node):
    """
    An HTML element node (e.g., <div class="foo">).
    
    Has a tag name, attributes dict, and children.
    """

    # Void elements that cannot have children
    VOID_ELEMENTS = frozenset([
        'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input',
        'link', 'meta', 'param', 'source', 'track', 'wbr'
    ])

    # Elements that are displayed as block by default
    BLOCK_ELEMENTS = frozenset([
        'html', 'body', 'article', 'aside', 'blockquote', 'details', 'dialog',
        'dd', 'div', 'dl', 'dt', 'fieldset', 'figcaption', 'figure', 'footer',
        'form', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'header', 'hgroup', 'hr',
        'li', 'main', 'nav', 'ol', 'p', 'pre', 'section', 'table', 'ul',
        'tr', 'td', 'th', 'thead', 'tbody', 'tfoot', 'caption',
        'address', 'summary'
    ])

    # Inline elements
    INLINE_ELEMENTS = frozenset([
        'a', 'abbr', 'b', 'bdi', 'bdo', 'br', 'cite', 'code', 'data',
        'dfn', 'em', 'i', 'img', 'kbd', 'mark', 'q', 'rp', 'rt', 'ruby',
        's', 'samp', 'small', 'span', 'strong', 'sub', 'sup', 'time',
        'u', 'var', 'wbr'
    ])

    def __init__(self, tag_name, attributes=None):
        super().__init__()
        self.tag_name = tag_name.lower()
        self.attributes = attributes or {}

    @property
    def id(self):
        return self.attributes.get('id', '')

    @property
    def class_list(self):
        """Return list of CSS classes."""
        cls = self.attributes.get('class', '')
        return cls.split() if cls else []

    @property
    def is_void(self):
        return self.tag_name in self.VOID_ELEMENTS

    @property
    def is_block(self):
        return self.tag_name in self.BLOCK_ELEMENTS

    @property
    def is_inline(self):
        return self.tag_name in self.INLINE_ELEMENTS

    @property
    def inner_html(self):
        """Reconstruct inner HTML for debugging."""
        parts = []
        for child in self.children:
            if isinstance(child, Element):
                parts.append(child.outer_html)
            elif isinstance(child, Text):
                parts.append(child.data)
            elif isinstance(child, Comment):
                parts.append(f'<!--{child.data}-->')
        return ''.join(parts)

    @property
    def outer_html(self):
        """Reconstruct outer HTML for debugging."""
        attrs = ''
        for key, value in self.attributes.items():
            if value is True:
                attrs += f' {key}'
            else:
                attrs += f' {key}="{value}"'

        if self.is_void:
            return f'<{self.tag_name}{attrs}>'

        return f'<{self.tag_name}{attrs}>{self.inner_html}</{self.tag_name}>'

    def __repr__(self):
        attrs = ''
        if self.id:
            attrs += f' id="{self.id}"'
        cls = self.attributes.get('class', '')
        if cls:
            attrs += f' class="{cls}"'
        return f'<Element <{self.tag_name}{attrs}>>'


class Text(Node):
    """A text content node."""

    def __init__(self, data):
        super().__init__()
        self.data = data

    def __repr__(self):
        preview = self.data[:40].replace('\n', '\\n')
        return f'<Text "{preview}...">' if len(self.data) > 40 else f'<Text "{preview}">'


class Comment(Node):
    """An HTML comment node (<!-- ... -->)."""

    def __init__(self, data):
        super().__init__()
        self.data = data

    def __repr__(self):
        preview = self.data[:30]
        return f'<Comment "{preview}">'
