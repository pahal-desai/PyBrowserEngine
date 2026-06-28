"""
CSS Parser — Tokenizes and parses CSS stylesheets.

Parses CSS into structured Rule/Selector/Declaration objects.
Supports: tag, class, id, universal, descendant, and combined selectors.
Supports: colors (named, hex, rgb), lengths (px, em, %), keywords.
Supports: shorthand expansion, specificity, and !important.
"""

import re


# ═══════════════════════════════════════════════════════════════════════
# CSS Named Colors
# ═══════════════════════════════════════════════════════════════════════

NAMED_COLORS = {
    'black': '#000000', 'white': '#ffffff', 'red': '#ff0000',
    'green': '#008000', 'blue': '#0000ff', 'yellow': '#ffff00',
    'cyan': '#00ffff', 'magenta': '#ff00ff', 'silver': '#c0c0c0',
    'gray': '#808080', 'grey': '#808080', 'maroon': '#800000',
    'olive': '#808000', 'lime': '#00ff00', 'aqua': '#00ffff',
    'teal': '#008080', 'navy': '#000080', 'fuchsia': '#ff00ff',
    'purple': '#800080', 'orange': '#ffa500', 'pink': '#ffc0cb',
    'brown': '#a52a2a', 'coral': '#ff7f50', 'crimson': '#dc143c',
    'darkblue': '#00008b', 'darkcyan': '#008b8b', 'darkgray': '#a9a9a9',
    'darkgreen': '#006400', 'darkgrey': '#a9a9a9', 'darkmagenta': '#8b008b',
    'darkorange': '#ff8c00', 'darkred': '#8b0000', 'darkviolet': '#9400d3',
    'deeppink': '#ff1493', 'deepskyblue': '#00bfff', 'dimgray': '#696969',
    'dodgerblue': '#1e90ff', 'firebrick': '#b22222', 'forestgreen': '#228b22',
    'gold': '#ffd700', 'goldenrod': '#daa520', 'greenyellow': '#adff2f',
    'hotpink': '#ff69b4', 'indianred': '#cd5c5c', 'indigo': '#4b0082',
    'ivory': '#fffff0', 'khaki': '#f0e68c', 'lavender': '#e6e6fa',
    'lawngreen': '#7cfc00', 'lightblue': '#add8e6', 'lightcoral': '#f08080',
    'lightcyan': '#e0ffff', 'lightgray': '#d3d3d3', 'lightgreen': '#90ee90',
    'lightgrey': '#d3d3d3', 'lightpink': '#ffb6c1', 'lightyellow': '#ffffe0',
    'limegreen': '#32cd32', 'linen': '#faf0e6', 'mediumblue': '#0000cd',
    'midnightblue': '#191970', 'mintcream': '#f5fffa', 'mistyrose': '#ffe4e1',
    'moccasin': '#ffe4b5', 'oldlace': '#fdf5e6', 'olivedrab': '#6b8e23',
    'orangered': '#ff4500', 'orchid': '#da70d6', 'palegreen': '#98fb98',
    'palevioletred': '#db7093', 'papayawhip': '#ffefd5', 'peachpuff': '#ffdab9',
    'peru': '#cd853f', 'plum': '#dda0dd', 'powderblue': '#b0e0e6',
    'rosybrown': '#bc8f8f', 'royalblue': '#4169e1', 'saddlebrown': '#8b4513',
    'salmon': '#fa8072', 'sandybrown': '#f4a460', 'seagreen': '#2e8b57',
    'sienna': '#a0522d', 'skyblue': '#87ceeb', 'slateblue': '#6a5acd',
    'slategray': '#708090', 'snow': '#fffafa', 'springgreen': '#00ff7f',
    'steelblue': '#4682b4', 'tan': '#d2b48c', 'thistle': '#d8bfd8',
    'tomato': '#ff6347', 'turquoise': '#40e0d0', 'violet': '#ee82ee',
    'wheat': '#f5deb3', 'whitesmoke': '#f5f5f5', 'yellowgreen': '#9acd32',
    'rebeccapurple': '#663399', 'transparent': 'transparent',
    'inherit': 'inherit',
}


# ═══════════════════════════════════════════════════════════════════════
# Value Types
# ═══════════════════════════════════════════════════════════════════════

class CSSValue:
    """Base class for CSS values."""
    pass


class KeywordValue(CSSValue):
    """A CSS keyword (e.g., 'auto', 'bold', 'block')."""

    def __init__(self, keyword):
        self.keyword = keyword.lower()

    def __repr__(self):
        return f"Keyword({self.keyword})"

    def __str__(self):
        return self.keyword


class LengthValue(CSSValue):
    """A CSS length (e.g., '16px', '1.5em', '50%')."""

    def __init__(self, value, unit):
        self.value = float(value)
        self.unit = unit.lower()

    def to_px(self, parent_size=16.0, viewport_width=800):
        """Convert to pixels."""
        if self.unit == 'px':
            return self.value
        elif self.unit == 'em':
            return self.value * parent_size
        elif self.unit == 'rem':
            return self.value * 16.0  # root em
        elif self.unit == '%':
            return self.value / 100.0 * parent_size
        elif self.unit == 'pt':
            return self.value * 96.0 / 72.0
        elif self.unit == 'vw':
            return self.value / 100.0 * viewport_width
        elif self.unit == 'cm':
            return self.value * 96.0 / 2.54
        elif self.unit == 'mm':
            return self.value * 96.0 / 25.4
        elif self.unit == 'in':
            return self.value * 96.0
        else:
            return self.value

    def __repr__(self):
        return f"Length({self.value}{self.unit})"

    def __str__(self):
        if self.value == int(self.value):
            return f"{int(self.value)}{self.unit}"
        return f"{self.value}{self.unit}"


class ColorValue(CSSValue):
    """A CSS color value."""

    def __init__(self, r, g, b, a=1.0):
        self.r = max(0, min(255, int(r)))
        self.g = max(0, min(255, int(g)))
        self.b = max(0, min(255, int(b)))
        self.a = max(0.0, min(1.0, float(a)))

    def to_hex(self):
        """Convert to #RRGGBB hex string."""
        return f'#{self.r:02x}{self.g:02x}{self.b:02x}'

    def to_rgba(self):
        return (self.r, self.g, self.b, self.a)

    @staticmethod
    def from_hex(hex_str):
        """Parse #RGB or #RRGGBB."""
        hex_str = hex_str.lstrip('#')
        if len(hex_str) == 3:
            r = int(hex_str[0] * 2, 16)
            g = int(hex_str[1] * 2, 16)
            b = int(hex_str[2] * 2, 16)
        elif len(hex_str) == 6:
            r = int(hex_str[0:2], 16)
            g = int(hex_str[2:4], 16)
            b = int(hex_str[4:6], 16)
        elif len(hex_str) == 8:
            r = int(hex_str[0:2], 16)
            g = int(hex_str[2:4], 16)
            b = int(hex_str[4:6], 16)
            a = int(hex_str[6:8], 16) / 255.0
            return ColorValue(r, g, b, a)
        else:
            return ColorValue(0, 0, 0)
        return ColorValue(r, g, b)

    @staticmethod
    def from_name(name):
        """Parse a named color."""
        name = name.lower().strip()
        hex_val = NAMED_COLORS.get(name)
        if hex_val and hex_val.startswith('#'):
            return ColorValue.from_hex(hex_val)
        return None

    def __repr__(self):
        return f"Color({self.to_hex()})"

    def __str__(self):
        return self.to_hex()


class NumberValue(CSSValue):
    """A plain number (e.g., line-height: 1.5)."""

    def __init__(self, value):
        self.value = float(value)

    def __repr__(self):
        return f"Number({self.value})"

    def __str__(self):
        if self.value == int(self.value):
            return str(int(self.value))
        return str(self.value)


# ═══════════════════════════════════════════════════════════════════════
# Selectors
# ═══════════════════════════════════════════════════════════════════════

class SimpleSelector:
    """
    A simple selector: tag.class#id or combinations thereof.
    
    e.g., div, .foo, #bar, div.foo#bar
    """

    def __init__(self, tag=None, id_sel=None, classes=None):
        self.tag = tag.lower() if tag else None
        self.id = id_sel
        self.classes = classes or []

    @property
    def specificity(self):
        """
        Calculate specificity as (id_count, class_count, tag_count).
        Higher = more specific.
        """
        a = 1 if self.id else 0
        b = len(self.classes)
        c = 1 if self.tag and self.tag != '*' else 0
        return (a, b, c)

    def matches(self, element):
        """Check if this selector matches a DOM element."""
        from engine.dom import Element
        if not isinstance(element, Element):
            return False

        if self.tag and self.tag != '*' and element.tag_name != self.tag:
            return False
        if self.id and element.id != self.id:
            return False
        for cls in self.classes:
            if cls not in element.class_list:
                return False
        return True

    def __repr__(self):
        parts = []
        if self.tag:
            parts.append(self.tag)
        if self.id:
            parts.append(f'#{self.id}')
        for cls in self.classes:
            parts.append(f'.{cls}')
        return ''.join(parts) or '*'


class Selector:
    """
    A CSS selector, potentially with descendant combinators.
    
    e.g., "div p" is a descendant selector with two simple selectors.
    e.g., "div > p" is a child selector.
    """

    def __init__(self, parts=None, combinators=None):
        # parts: list of SimpleSelector
        # combinators: list of combinator strings (' ', '>', '+', '~')
        self.parts = parts or []
        self.combinators = combinators or []

    @property
    def specificity(self):
        """Combined specificity of all parts."""
        a = b = c = 0
        for part in self.parts:
            pa, pb, pc = part.specificity
            a += pa
            b += pb
            c += pc
        return (a, b, c)

    def matches(self, element):
        """Check if this selector matches an element (considering combinators)."""
        if not self.parts:
            return False

        # Match right-to-left
        parts = list(self.parts)
        combinators = list(self.combinators)

        # The rightmost part must match the element
        if not parts[-1].matches(element):
            return False

        # Walk up the tree checking ancestor selectors
        current = element
        for i in range(len(parts) - 2, -1, -1):
            part = parts[i]
            combinator = combinators[i] if i < len(combinators) else ' '

            if combinator == ' ':
                # Descendant: any ancestor must match
                matched = False
                current = current.parent
                while current:
                    from engine.dom import Element
                    if isinstance(current, Element) and part.matches(current):
                        matched = True
                        break
                    current = current.parent
                if not matched:
                    return False

            elif combinator == '>':
                # Child: immediate parent must match
                current = current.parent
                from engine.dom import Element
                if not current or not isinstance(current, Element) or not part.matches(current):
                    return False

            elif combinator == '+':
                # Adjacent sibling
                prev = current.previous_sibling
                from engine.dom import Element
                while prev and not isinstance(prev, Element):
                    prev = prev.previous_sibling
                if not prev or not part.matches(prev):
                    return False
                current = prev

            elif combinator == '~':
                # General sibling
                if current.parent is None:
                    return False
                matched = False
                from engine.dom import Element
                for sibling in current.parent.children:
                    if sibling is current:
                        break
                    if isinstance(sibling, Element) and part.matches(sibling):
                        matched = True
                        break
                if not matched:
                    return False

        return True

    def __repr__(self):
        parts_strs = [repr(p) for p in self.parts]
        if not self.combinators:
            return ' '.join(parts_strs)
        result = str(self.parts[0])
        for i, comb in enumerate(self.combinators):
            if i + 1 < len(self.parts):
                if comb == ' ':
                    result += f' {self.parts[i + 1]}'
                else:
                    result += f' {comb} {self.parts[i + 1]}'
        return result


# ═══════════════════════════════════════════════════════════════════════
# Declarations and Rules
# ═══════════════════════════════════════════════════════════════════════

class Declaration:
    """A single CSS declaration: property: value."""

    def __init__(self, property_name, value, important=False):
        self.property = property_name.lower().strip()
        self.value = value  # raw string
        self.important = important
        self._parsed_value = None

    @property
    def parsed(self):
        """Lazily parse the value."""
        if self._parsed_value is None:
            self._parsed_value = parse_value(self.value)
        return self._parsed_value

    def __repr__(self):
        imp = ' !important' if self.important else ''
        return f'{self.property}: {self.value}{imp}'


class Rule:
    """A CSS rule: selectors { declarations }."""

    def __init__(self, selectors=None, declarations=None):
        self.selectors = selectors or []
        self.declarations = declarations or []

    def __repr__(self):
        sels = ', '.join(repr(s) for s in self.selectors)
        decls = '; '.join(repr(d) for d in self.declarations)
        return f'{sels} {{ {decls} }}'


class Stylesheet:
    """A complete CSS stylesheet — a list of rules."""

    def __init__(self, rules=None):
        self.rules = rules or []

    def __repr__(self):
        return f'Stylesheet({len(self.rules)} rules)'


# ═══════════════════════════════════════════════════════════════════════
# CSS Parser
# ═══════════════════════════════════════════════════════════════════════

class CSSParser:
    """
    Parses a CSS string into a Stylesheet.
    
    Usage:
        parser = CSSParser()
        stylesheet = parser.parse(css_string)
    """

    def __init__(self):
        self.source = ''
        self.pos = 0

    def parse(self, css):
        """Parse a CSS string and return a Stylesheet."""
        self.source = css
        self.pos = 0
        rules = []

        while not self._eof():
            self._skip_whitespace_and_comments()
            if self._eof():
                break

            # Skip @rules for now (basic handling)
            if self._peek() == '@':
                self._skip_at_rule()
                continue

            rule = self._parse_rule()
            if rule and rule.declarations:
                rules.append(rule)

        return Stylesheet(rules)

    def _eof(self):
        return self.pos >= len(self.source)

    def _peek(self):
        return self.source[self.pos] if not self._eof() else ''

    def _advance(self, count=1):
        result = self.source[self.pos:self.pos + count]
        self.pos += count
        return result

    def _skip_whitespace(self):
        while not self._eof() and self.source[self.pos] in ' \t\n\r\f':
            self.pos += 1

    def _skip_whitespace_and_comments(self):
        while not self._eof():
            self._skip_whitespace()
            if self.source[self.pos:self.pos + 2] == '/*':
                self._skip_comment()
            else:
                break

    def _skip_comment(self):
        """Skip a /* ... */ comment."""
        self.pos += 2  # skip /*
        while not self._eof():
            if self.source[self.pos:self.pos + 2] == '*/':
                self.pos += 2
                return
            self.pos += 1

    def _skip_at_rule(self):
        """Skip @import, @media, @charset, etc. (basic handling)."""
        depth = 0
        while not self._eof():
            ch = self._peek()
            if ch == '{':
                depth += 1
            elif ch == '}':
                if depth == 0:
                    self._advance()
                    return
                depth -= 1
                if depth == 0:
                    self._advance()
                    return
            elif ch == ';' and depth == 0:
                self._advance()
                return
            self._advance()

    def _parse_rule(self):
        """Parse a CSS rule: selectors { declarations }."""
        # Parse selectors
        selectors = self._parse_selectors()
        if not selectors:
            # Error recovery: skip to next rule
            while not self._eof() and self._peek() not in ('{', '}'):
                self._advance()
            if self._peek() == '{':
                self._skip_block()
            return None

        # Expect {
        self._skip_whitespace_and_comments()
        if self._peek() != '{':
            return None
        self._advance()  # skip {

        # Parse declarations
        declarations = self._parse_declarations()

        # Expect }
        self._skip_whitespace_and_comments()
        if self._peek() == '}':
            self._advance()

        return Rule(selectors, declarations)

    def _skip_block(self):
        """Skip a { ... } block."""
        if self._peek() == '{':
            self._advance()
        depth = 1
        while not self._eof() and depth > 0:
            ch = self._advance()
            if ch == '{':
                depth += 1
            elif ch == '}':
                depth -= 1

    def _parse_selectors(self):
        """Parse a comma-separated list of selectors."""
        selectors = []

        sel = self._parse_selector()
        if sel:
            selectors.append(sel)

        while not self._eof():
            self._skip_whitespace_and_comments()
            if self._peek() == ',':
                self._advance()
                self._skip_whitespace_and_comments()
                sel = self._parse_selector()
                if sel:
                    selectors.append(sel)
            else:
                break

        return selectors

    def _parse_selector(self):
        """Parse a single selector (potentially compound with combinators)."""
        self._skip_whitespace_and_comments()

        parts = []
        combinators = []

        simple = self._parse_simple_selector()
        if not simple:
            return None
        parts.append(simple)

        while not self._eof():
            # Check for combinator or end of selector
            self._skip_whitespace_and_comments()

            if self._eof() or self._peek() in ('{', ',', ')'):
                break

            # Check for explicit combinators
            combinator = ' '
            if self._peek() in ('>', '+', '~'):
                combinator = self._advance()
                self._skip_whitespace_and_comments()

            simple = self._parse_simple_selector()
            if not simple:
                break

            combinators.append(combinator)
            parts.append(simple)

        if not parts:
            return None

        return Selector(parts, combinators)

    def _parse_simple_selector(self):
        """Parse a simple selector: tag.class#id or combinations."""
        tag = None
        id_sel = None
        classes = []

        if self._eof() or self._peek() in ('{', ',', ')', '>', '+', '~'):
            return None

        # Parse tag name (or *)
        if self._peek() == '*':
            tag = '*'
            self._advance()
        elif self._peek().isalpha() or self._peek() == '-':
            tag = self._parse_identifier()

        # Parse #id and .class modifiers
        while not self._eof():
            if self._peek() == '#':
                self._advance()
                id_sel = self._parse_identifier()
            elif self._peek() == '.':
                self._advance()
                classes.append(self._parse_identifier())
            elif self._peek() == '[':
                # Skip attribute selectors for now
                self._skip_until(']')
                if not self._eof():
                    self._advance()
            elif self._peek() == ':':
                # Skip pseudo-classes/elements for now
                self._advance()
                if self._peek() == ':':
                    self._advance()
                self._parse_identifier()
                if self._peek() == '(':
                    self._skip_until(')')
                    if not self._eof():
                        self._advance()
            else:
                break

        if tag is None and id_sel is None and not classes:
            return None

        return SimpleSelector(tag, id_sel, classes)

    def _parse_identifier(self):
        """Parse a CSS identifier."""
        start = self.pos
        while not self._eof() and (self._peek().isalnum() or self._peek() in '-_'):
            self.pos += 1
        return self.source[start:self.pos]

    def _skip_until(self, char):
        """Skip until a specific character."""
        while not self._eof() and self._peek() != char:
            self.pos += 1

    def _parse_declarations(self):
        """Parse declarations inside a { } block."""
        declarations = []

        while not self._eof():
            self._skip_whitespace_and_comments()

            if self._peek() == '}' or self._eof():
                break

            decl = self._parse_declaration()
            if decl:
                # Expand shorthand properties
                expanded = expand_shorthand(decl)
                declarations.extend(expanded)

            # Skip semicolons
            self._skip_whitespace_and_comments()
            if self._peek() == ';':
                self._advance()

        return declarations

    def _parse_declaration(self):
        """Parse a single declaration: property: value."""
        self._skip_whitespace_and_comments()

        # Parse property name
        prop_start = self.pos
        while not self._eof() and self._peek() not in (':', ';', '}'):
            self.pos += 1
        prop_name = self.source[prop_start:self.pos].strip()

        if not prop_name or self._peek() != ':':
            # Skip to next ; or }
            while not self._eof() and self._peek() not in (';', '}'):
                self.pos += 1
            return None

        self._advance()  # skip :

        # Parse value
        val_start = self.pos
        important = False
        paren_depth = 0

        while not self._eof():
            ch = self._peek()
            if ch == '(':
                paren_depth += 1
            elif ch == ')':
                paren_depth -= 1
            elif ch in (';', '}') and paren_depth <= 0:
                break
            self.pos += 1

        value_str = self.source[val_start:self.pos].strip()

        # Check for !important
        if value_str.endswith('!important'):
            value_str = value_str[:-10].strip()
            important = True
        elif '!important' in value_str:
            value_str = value_str.replace('!important', '').strip()
            important = True

        if not prop_name or not value_str:
            return None

        return Declaration(prop_name, value_str, important)


# ═══════════════════════════════════════════════════════════════════════
# Value Parsing
# ═══════════════════════════════════════════════════════════════════════

def parse_value(value_str):
    """Parse a CSS value string into a typed CSSValue."""
    value_str = value_str.strip()

    if not value_str:
        return KeywordValue('')

    # Try color
    color = parse_color(value_str)
    if color:
        return color

    # Try length
    length = parse_length(value_str)
    if length:
        return length

    # Try number
    try:
        num = float(value_str)
        return NumberValue(num)
    except ValueError:
        pass

    # Default: keyword
    return KeywordValue(value_str)


def parse_color(value_str):
    """Try to parse a CSS color value."""
    value_str = value_str.strip().lower()

    # Named color
    if value_str in NAMED_COLORS:
        if value_str == 'transparent':
            return ColorValue(0, 0, 0, 0.0)
        hex_val = NAMED_COLORS[value_str]
        return ColorValue.from_hex(hex_val)

    # Hex color
    if value_str.startswith('#'):
        return ColorValue.from_hex(value_str)

    # rgb() / rgba()
    rgb_match = re.match(
        r'rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([\d.]+)\s*)?\)',
        value_str
    )
    if rgb_match:
        r, g, b = int(rgb_match.group(1)), int(rgb_match.group(2)), int(rgb_match.group(3))
        a = float(rgb_match.group(4)) if rgb_match.group(4) else 1.0
        return ColorValue(r, g, b, a)

    return None


def parse_length(value_str):
    """Try to parse a CSS length value."""
    value_str = value_str.strip()

    if value_str == '0':
        return LengthValue(0, 'px')

    match = re.match(r'^(-?\d*\.?\d+)(px|em|rem|%|pt|vw|vh|cm|mm|in|ex|ch)$', value_str)
    if match:
        return LengthValue(match.group(1), match.group(2))

    return None


# ═══════════════════════════════════════════════════════════════════════
# Shorthand Expansion
# ═══════════════════════════════════════════════════════════════════════

def expand_shorthand(decl):
    """Expand shorthand CSS properties into individual declarations."""
    prop = decl.property
    value = decl.value
    important = decl.important

    if prop in ('margin', 'padding'):
        return _expand_box_shorthand(prop, value, important)
    elif prop == 'border':
        return _expand_border_shorthand(value, important)
    elif prop == 'background':
        return _expand_background_shorthand(value, important)
    elif prop == 'font':
        return _expand_font_shorthand(value, important)
    elif prop == 'border-radius':
        return [decl]  # Keep as-is for now
    else:
        return [decl]


def _expand_box_shorthand(prop, value, important):
    """Expand margin/padding shorthand."""
    parts = value.split()

    if len(parts) == 1:
        top = right = bottom = left = parts[0]
    elif len(parts) == 2:
        top = bottom = parts[0]
        right = left = parts[1]
    elif len(parts) == 3:
        top = parts[0]
        right = left = parts[1]
        bottom = parts[2]
    elif len(parts) >= 4:
        top, right, bottom, left = parts[0], parts[1], parts[2], parts[3]
    else:
        return [Declaration(prop, value, important)]

    return [
        Declaration(f'{prop}-top', top, important),
        Declaration(f'{prop}-right', right, important),
        Declaration(f'{prop}-bottom', bottom, important),
        Declaration(f'{prop}-left', left, important),
    ]


def _expand_border_shorthand(value, important):
    """Expand border shorthand: border: 1px solid black."""
    parts = value.split()
    width = '0px'
    style_val = 'none'
    color = 'black'

    for part in parts:
        if parse_length(part):
            width = part
        elif part in ('solid', 'dashed', 'dotted', 'double', 'groove',
                       'ridge', 'inset', 'outset', 'none', 'hidden'):
            style_val = part
        else:
            color = part

    return [
        Declaration('border-top-width', width, important),
        Declaration('border-right-width', width, important),
        Declaration('border-bottom-width', width, important),
        Declaration('border-left-width', width, important),
        Declaration('border-top-style', style_val, important),
        Declaration('border-right-style', style_val, important),
        Declaration('border-bottom-style', style_val, important),
        Declaration('border-left-style', style_val, important),
        Declaration('border-top-color', color, important),
        Declaration('border-right-color', color, important),
        Declaration('border-bottom-color', color, important),
        Declaration('border-left-color', color, important),
    ]


def _expand_background_shorthand(value, important):
    """Expand background shorthand (simplified)."""
    # Just treat it as background-color if it looks like a color
    color = parse_color(value)
    if color:
        return [Declaration('background-color', value, important)]
    return [Declaration('background-color', value, important)]


def _expand_font_shorthand(value, important):
    """Expand font shorthand (simplified)."""
    # Basic: just keep it as-is
    return [Declaration('font', value, important)]


# ═══════════════════════════════════════════════════════════════════════
# Inline Style Parsing
# ═══════════════════════════════════════════════════════════════════════

def parse_inline_style(style_str):
    """Parse an inline style attribute value into a list of Declarations."""
    if not style_str:
        return []

    declarations = []
    for part in style_str.split(';'):
        part = part.strip()
        if ':' not in part:
            continue
        prop, value = part.split(':', 1)
        prop = prop.strip()
        value = value.strip()

        important = False
        if value.endswith('!important'):
            value = value[:-10].strip()
            important = True

        if prop and value:
            decl = Declaration(prop, value, important)
            expanded = expand_shorthand(decl)
            declarations.extend(expanded)

    return declarations


# ═══════════════════════════════════════════════════════════════════════
# Main Entry Point
# ═══════════════════════════════════════════════════════════════════════

def parse_css(css_string):
    """
    Parse a CSS string and return a Stylesheet.
    
    Usage:
        stylesheet = parse_css('div { color: red; }')
    """
    parser = CSSParser()
    return parser.parse(css_string)
