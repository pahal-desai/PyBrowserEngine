"""
Style Resolution Engine — Matches CSS rules to DOM elements.

Implements:
- Selector matching against DOM elements
- Cascade ordering (specificity, source order, !important)
- Property inheritance (color, font-size, etc.)
- Default user-agent stylesheet
- Produces a StyledNode tree for the layout engine
"""

from engine.dom import Element, Text, Document
from engine.css_parser import (
    parse_css, parse_inline_style, parse_value, parse_color, parse_length,
    ColorValue, LengthValue, KeywordValue, NumberValue,
)

# ═══════════════════════════════════════════════════════════════════════
# Properties that are inherited by default
# ═══════════════════════════════════════════════════════════════════════

INHERITED_PROPERTIES = frozenset([
    'color', 'font-family', 'font-size', 'font-style', 'font-weight',
    'font-variant', 'letter-spacing', 'line-height', 'text-align',
    'text-indent', 'text-transform', 'visibility', 'white-space',
    'word-spacing', 'list-style-type', 'list-style-position',
    'cursor', 'direction',
])

# ═══════════════════════════════════════════════════════════════════════
# Default (User-Agent) Stylesheet
# ═══════════════════════════════════════════════════════════════════════

USER_AGENT_CSS = """
html {
    display: block;
    font-size: 16px;
    font-family: sans-serif;
    color: #000000;
}

body {
    display: block;
    margin: 8px;
}

head, title, meta, link, script, style {
    display: none;
}

h1 { display: block; font-size: 32px; font-weight: bold; margin-top: 21px; margin-bottom: 21px; }
h2 { display: block; font-size: 24px; font-weight: bold; margin-top: 19px; margin-bottom: 19px; }
h3 { display: block; font-size: 19px; font-weight: bold; margin-top: 18px; margin-bottom: 18px; }
h4 { display: block; font-size: 16px; font-weight: bold; margin-top: 21px; margin-bottom: 21px; }
h5 { display: block; font-size: 13px; font-weight: bold; margin-top: 22px; margin-bottom: 22px; }
h6 { display: block; font-size: 11px; font-weight: bold; margin-top: 24px; margin-bottom: 24px; }

p { display: block; margin-top: 16px; margin-bottom: 16px; }

div { display: block; }
article, aside, footer, header, main, nav, section { display: block; }
figure { display: block; margin-top: 16px; margin-bottom: 16px; margin-left: 40px; margin-right: 40px; }
figcaption { display: block; }

a { color: #0066cc; text-decoration: underline; }
strong, b { font-weight: bold; }
em, i { font-style: italic; }
u { text-decoration: underline; }
s, del, strike { text-decoration: line-through; }

ul { display: block; margin-top: 16px; margin-bottom: 16px; padding-left: 40px; list-style-type: disc; }
ol { display: block; margin-top: 16px; margin-bottom: 16px; padding-left: 40px; list-style-type: decimal; }
li { display: list-item; }

pre { display: block; font-family: monospace; white-space: pre; margin-top: 16px; margin-bottom: 16px;
      background-color: #f4f4f4; padding: 10px; }
code { font-family: monospace; background-color: #f0f0f0; }
kbd { font-family: monospace; }
samp { font-family: monospace; }

blockquote { display: block; margin-top: 16px; margin-bottom: 16px; margin-left: 40px; margin-right: 40px;
             padding-left: 15px; border-left-width: 4px; border-left-style: solid; border-left-color: #cccccc; }

hr { display: block; margin-top: 8px; margin-bottom: 8px; border-top-width: 1px; border-top-style: solid;
     border-top-color: #cccccc; }

table { display: table; border-collapse: separate; border-spacing: 2px; }
tr { display: table-row; }
td, th { display: table-cell; padding: 4px; }
th { font-weight: bold; text-align: center; }
thead { display: table-header-group; }
tbody { display: table-row-group; }
tfoot { display: table-footer-group; }

img { display: inline; }

br { display: block; }

small { font-size: 13px; }
big { font-size: 19px; }
sub { font-size: 13px; }
sup { font-size: 13px; }
mark { background-color: #ffff00; }
abbr { text-decoration: underline; }
address { display: block; font-style: italic; }
details { display: block; }
summary { display: block; }
"""

_user_agent_stylesheet = None


def get_user_agent_stylesheet():
    """Get the cached user-agent stylesheet."""
    global _user_agent_stylesheet
    if _user_agent_stylesheet is None:
        _user_agent_stylesheet = parse_css(USER_AGENT_CSS)
    return _user_agent_stylesheet


# ═══════════════════════════════════════════════════════════════════════
# Default Property Values
# ═══════════════════════════════════════════════════════════════════════

DEFAULT_STYLES = {
    'display': 'inline',
    'color': '#000000',
    'background-color': 'transparent',
    'font-size': '16px',
    'font-family': 'sans-serif',
    'font-weight': 'normal',
    'font-style': 'normal',
    'text-align': 'left',
    'text-decoration': 'none',
    'text-indent': '0px',
    'text-transform': 'none',
    'line-height': '1.2',
    'white-space': 'normal',
    'margin-top': '0px',
    'margin-right': '0px',
    'margin-bottom': '0px',
    'margin-left': '0px',
    'padding-top': '0px',
    'padding-right': '0px',
    'padding-bottom': '0px',
    'padding-left': '0px',
    'border-top-width': '0px',
    'border-right-width': '0px',
    'border-bottom-width': '0px',
    'border-left-width': '0px',
    'border-top-style': 'none',
    'border-right-style': 'none',
    'border-bottom-style': 'none',
    'border-left-style': 'none',
    'border-top-color': '#000000',
    'border-right-color': '#000000',
    'border-bottom-color': '#000000',
    'border-left-color': '#000000',
    'width': 'auto',
    'height': 'auto',
    'max-width': 'none',
    'min-width': '0px',
    'overflow': 'visible',
    'visibility': 'visible',
    'list-style-type': 'none',
    'cursor': 'auto',
    'vertical-align': 'baseline',
    'letter-spacing': 'normal',
    'word-spacing': 'normal',
    'border-collapse': 'separate',
    'border-spacing': '2px',
}


# ═══════════════════════════════════════════════════════════════════════
# Styled Node
# ═══════════════════════════════════════════════════════════════════════

class StyledNode:
    """
    A DOM node paired with its computed CSS styles.
    
    This is the output of the style resolution step and the input
    to the layout engine.
    """

    def __init__(self, node, specified_styles=None, children=None):
        self.node = node
        self.specified = specified_styles or {}
        self.children = children or []
        self.parent = None

    def get(self, property_name, default=None):
        """Get a computed style value."""
        val = self.specified.get(property_name)
        if val is not None:
            return val
        if default is not None:
            return default
        return DEFAULT_STYLES.get(property_name, '')

    def get_color(self, property_name, default='#000000'):
        """Get a color property as a hex string."""
        val = self.get(property_name, default)
        if isinstance(val, str):
            color = parse_color(val)
            if color:
                return color.to_hex()
            return val
        return default

    def get_px(self, property_name, parent_size=None, default=0.0):
        """Get a length property in pixels."""
        val = self.get(property_name)
        if val is None or val == '' or val == 'auto' or val == 'none':
            return default

        if isinstance(val, str):
            length = parse_length(val)
            if length:
                psize = parent_size if parent_size else 16.0
                return length.to_px(psize)
            try:
                return float(val)
            except ValueError:
                return default

        return default

    @property
    def display(self):
        """Get the display property."""
        return self.get('display', 'inline')

    @property
    def is_block(self):
        return self.display in ('block', 'list-item', 'table',
                                'table-row', 'table-cell',
                                'table-header-group', 'table-row-group',
                                'table-footer-group')

    @property
    def is_inline(self):
        return self.display in ('inline', 'inline-block')

    @property
    def is_none(self):
        return self.display == 'none'

    def __repr__(self):
        if isinstance(self.node, Element):
            return f'<StyledNode <{self.node.tag_name}>>'
        elif isinstance(self.node, Text):
            return f'<StyledNode Text>'
        return f'<StyledNode {type(self.node).__name__}>'


# ═══════════════════════════════════════════════════════════════════════
# Style Resolution
# ═══════════════════════════════════════════════════════════════════════

def build_style_tree(document, stylesheets=None):
    """
    Build a styled tree from a DOM document and CSS stylesheets.
    
    Args:
        document: The DOM Document node
        stylesheets: List of author Stylesheet objects (from <style> blocks)
    
    Returns:
        StyledNode tree rooted at <html>
    """
    if stylesheets is None:
        stylesheets = []

    # Combine user-agent + author stylesheets
    ua_stylesheet = get_user_agent_stylesheet()
    all_rules = _collect_rules(ua_stylesheet, is_ua=True)
    for ss in stylesheets:
        all_rules.extend(_collect_rules(ss, is_ua=False))

    # Find the <html> element (or the first Element child)
    root = None
    for child in document.children:
        if isinstance(child, Element):
            root = child
            break

    if root is None:
        # Fallback: create a minimal styled node
        return StyledNode(document)

    return _style_node(root, all_rules, parent_styled=None)


def _collect_rules(stylesheet, is_ua=False):
    """Collect all (selector, declarations, source_order, is_ua) tuples."""
    rules = []
    for i, rule in enumerate(stylesheet.rules):
        for selector in rule.selectors:
            rules.append((selector, rule.declarations, i, is_ua))
    return rules


def _style_node(node, all_rules, parent_styled=None):
    """Recursively style a DOM node and its children."""
    if isinstance(node, Element):
        # Compute styles for this element
        styles = _compute_styles(node, all_rules, parent_styled)
        styled = StyledNode(node, styles)
        styled.parent = parent_styled

        # Recursively style children
        for child in node.children:
            child_styled = _style_node(child, all_rules, styled)
            if child_styled is not None:
                child_styled.parent = styled
                styled.children.append(child_styled)

        return styled

    elif isinstance(node, Text):
        # Text nodes inherit styles from parent
        styles = {}
        if parent_styled:
            for prop in INHERITED_PROPERTIES:
                val = parent_styled.get(prop)
                if val:
                    styles[prop] = val
        styled = StyledNode(node, styles)
        styled.parent = parent_styled
        return styled

    return None


def _compute_styles(element, all_rules, parent_styled):
    """Compute the specified styles for an element by matching CSS rules."""
    # Start with inherited properties from parent
    styles = {}
    if parent_styled:
        for prop in INHERITED_PROPERTIES:
            val = parent_styled.get(prop)
            if val:
                styles[prop] = val

    # Collect matching rules with their specificity and source order
    matching_decls = []  # (specificity, source_order, is_ua, declaration)

    for selector, declarations, source_order, is_ua in all_rules:
        if selector.matches(element):
            spec = selector.specificity
            for decl in declarations:
                matching_decls.append((spec, source_order, is_ua, decl))

    # Sort by cascade order:
    # 1. !important (higher wins)
    # 2. is_ua (author > user-agent, unless !important)
    # 3. specificity
    # 4. source order (later wins)
    def cascade_key(item):
        spec, order, is_ua, decl = item
        important = 1 if decl.important else 0
        origin = 0 if is_ua else 1  # author > ua
        return (important, origin, spec, order)

    matching_decls.sort(key=cascade_key)

    # Apply declarations in order (later overrides earlier)
    for _, _, _, decl in matching_decls:
        styles[decl.property] = decl.value

    # Apply inline styles (highest specificity)
    inline_style = element.attributes.get('style', '')
    if inline_style:
        inline_decls = parse_inline_style(inline_style)
        for decl in inline_decls:
            styles[decl.property] = decl.value

    # Handle 'inherit' keyword
    if parent_styled:
        for prop, val in list(styles.items()):
            if val == 'inherit':
                styles[prop] = parent_styled.get(prop, DEFAULT_STYLES.get(prop, ''))

    return styles
