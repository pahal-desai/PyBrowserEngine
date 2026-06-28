"""
Unit tests for the CSS parser.
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.css_parser import (
    parse_css, parse_color, parse_length, parse_inline_style,
    CSSParser, ColorValue, LengthValue, KeywordValue,
    SimpleSelector, Selector,
)
from engine.dom import Element


def test_basic_rule():
    """Test parsing a basic CSS rule."""
    ss = parse_css('div { color: red; }')
    assert len(ss.rules) == 1
    rule = ss.rules[0]
    assert len(rule.selectors) == 1
    assert len(rule.declarations) >= 1


def test_multiple_rules():
    """Test parsing multiple rules."""
    css = '''
    h1 { color: blue; font-size: 32px; }
    p { margin: 16px; }
    .foo { background-color: #ff0000; }
    '''
    ss = parse_css(css)
    assert len(ss.rules) >= 3


def test_selectors():
    """Test various selector types."""
    css = '''
    div { color: red; }
    .foo { color: green; }
    #bar { color: blue; }
    div.foo { color: yellow; }
    div .inner { color: purple; }
    '''
    ss = parse_css(css)
    assert len(ss.rules) >= 5


def test_selector_matching():
    """Test that selectors match elements correctly."""
    # Tag selector
    sel = SimpleSelector(tag='div')
    div = Element('div')
    p = Element('p')
    assert sel.matches(div) is True
    assert sel.matches(p) is False

    # Class selector
    sel = SimpleSelector(classes=['foo'])
    el = Element('div', {'class': 'foo bar'})
    assert sel.matches(el) is True
    el2 = Element('div', {'class': 'baz'})
    assert sel.matches(el2) is False

    # ID selector
    sel = SimpleSelector(id_sel='main')
    el = Element('div', {'id': 'main'})
    assert sel.matches(el) is True
    el2 = Element('div', {'id': 'other'})
    assert sel.matches(el2) is False

    # Combined
    sel = SimpleSelector(tag='div', classes=['foo'])
    el = Element('div', {'class': 'foo'})
    assert sel.matches(el) is True
    el2 = Element('span', {'class': 'foo'})
    assert sel.matches(el2) is False


def test_specificity():
    """Test specificity calculation."""
    # Tag only: (0, 0, 1)
    sel1 = SimpleSelector(tag='div')
    assert sel1.specificity == (0, 0, 1)

    # Class only: (0, 1, 0)
    sel2 = SimpleSelector(classes=['foo'])
    assert sel2.specificity == (0, 1, 0)

    # ID only: (1, 0, 0)
    sel3 = SimpleSelector(id_sel='bar')
    assert sel3.specificity == (1, 0, 0)

    # Combined
    sel4 = SimpleSelector(tag='div', classes=['foo', 'bar'], id_sel='baz')
    assert sel4.specificity == (1, 2, 1)


def test_color_parsing():
    """Test CSS color parsing."""
    # Named colors
    c = parse_color('red')
    assert c is not None
    assert c.r == 255 and c.g == 0 and c.b == 0

    c = parse_color('blue')
    assert c.r == 0 and c.g == 0 and c.b == 255

    # Hex colors
    c = parse_color('#ff0000')
    assert c.r == 255 and c.g == 0 and c.b == 0

    c = parse_color('#0f0')
    assert c.r == 0 and c.g == 255 and c.b == 0

    # rgb()
    c = parse_color('rgb(128, 64, 32)')
    assert c.r == 128 and c.g == 64 and c.b == 32

    # rgba()
    c = parse_color('rgba(255, 0, 0, 0.5)')
    assert c.r == 255 and c.a == 0.5


def test_length_parsing():
    """Test CSS length parsing."""
    l = parse_length('16px')
    assert l is not None
    assert l.value == 16 and l.unit == 'px'
    assert l.to_px() == 16

    l = parse_length('2em')
    assert l.value == 2 and l.unit == 'em'
    assert l.to_px(16) == 32

    l = parse_length('50%')
    assert l.value == 50 and l.unit == '%'
    assert l.to_px(200) == 100

    l = parse_length('0')
    assert l is not None
    assert l.to_px() == 0


def test_shorthand_expansion():
    """Test shorthand property expansion."""
    # margin shorthand
    ss = parse_css('div { margin: 10px 20px; }')
    rule = ss.rules[0]
    decls = {d.property: d.value for d in rule.declarations}
    assert decls.get('margin-top') == '10px'
    assert decls.get('margin-right') == '20px'
    assert decls.get('margin-bottom') == '10px'
    assert decls.get('margin-left') == '20px'

    # padding shorthand (4 values)
    ss2 = parse_css('div { padding: 1px 2px 3px 4px; }')
    rule2 = ss2.rules[0]
    decls2 = {d.property: d.value for d in rule2.declarations}
    assert decls2.get('padding-top') == '1px'
    assert decls2.get('padding-right') == '2px'
    assert decls2.get('padding-bottom') == '3px'
    assert decls2.get('padding-left') == '4px'


def test_important():
    """Test !important flag."""
    ss = parse_css('div { color: red !important; }')
    rule = ss.rules[0]
    assert any(d.important for d in rule.declarations)


def test_inline_style():
    """Test inline style parsing."""
    decls = parse_inline_style('color: red; font-size: 16px; margin: 10px')
    props = {d.property: d.value for d in decls}
    assert 'color' in props
    assert 'font-size' in props
    # margin should be expanded
    assert 'margin-top' in props


def test_comments():
    """Test CSS comment handling."""
    css = '''
    /* This is a comment */
    div { color: red; /* inline comment */ font-size: 16px; }
    /* Another comment */
    p { margin: 10px; }
    '''
    ss = parse_css(css)
    assert len(ss.rules) >= 2


def test_universal_selector():
    """Test universal selector *."""
    ss = parse_css('* { margin: 0; }')
    assert len(ss.rules) == 1
    sel = ss.rules[0].selectors[0]
    assert sel.parts[0].tag == '*'


def test_comma_selectors():
    """Test comma-separated selector lists."""
    ss = parse_css('h1, h2, h3 { color: blue; }')
    assert len(ss.rules) == 1
    rule = ss.rules[0]
    assert len(rule.selectors) == 3


if __name__ == '__main__':
    tests = [
        test_basic_rule,
        test_multiple_rules,
        test_selectors,
        test_selector_matching,
        test_specificity,
        test_color_parsing,
        test_length_parsing,
        test_shorthand_expansion,
        test_important,
        test_inline_style,
        test_comments,
        test_universal_selector,
        test_comma_selectors,
    ]

    passed = 0
    failed = 0
    for test in tests:
        try:
            test()
            print(f'  ✓ {test.__name__}')
            passed += 1
        except Exception as e:
            print(f'  ✗ {test.__name__}: {e}')
            import traceback
            traceback.print_exc()
            failed += 1

    print(f'\n{passed} passed, {failed} failed')
    sys.exit(1 if failed > 0 else 0)
