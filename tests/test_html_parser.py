"""
Unit tests for the HTML parser.
"""

import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.html_parser import parse_html
from engine.dom import Document, Element, Text, Comment


def test_basic_parsing():
    """Test basic HTML parsing."""
    doc = parse_html('<html><body><h1>Hello</h1></body></html>')
    assert isinstance(doc, Document)
    assert doc.title == ''

    body = doc.body
    assert body is not None
    assert isinstance(body, Element)
    assert body.tag_name == 'body'


def test_title():
    """Test <title> extraction."""
    doc = parse_html('<html><head><title>My Page</title></head><body></body></html>')
    assert doc.title == 'My Page'


def test_attributes():
    """Test attribute parsing."""
    doc = parse_html('<div id="main" class="container large" data-x="123"></div>')
    body = doc.body
    div = None
    for el in doc.walk_elements():
        if el.tag_name == 'div':
            div = el
            break
    assert div is not None
    assert div.attributes['id'] == 'main'
    assert div.attributes['class'] == 'container large'
    assert div.attributes['data-x'] == '123'
    assert div.id == 'main'
    assert 'container' in div.class_list
    assert 'large' in div.class_list


def test_void_elements():
    """Test void element handling (br, img, hr, etc.)."""
    doc = parse_html('<p>Line 1<br>Line 2</p>')
    # br should not consume Line 2 as a child
    p = None
    for el in doc.walk_elements():
        if el.tag_name == 'p':
            p = el
            break
    assert p is not None
    # Should have: Text("Line 1"), Element(br), Text("Line 2")
    assert len(p.children) >= 3


def test_character_entities():
    """Test HTML entity decoding."""
    doc = parse_html('<p>&amp; &lt; &gt; &quot; &#65; &#x41;</p>')
    p = None
    for el in doc.walk_elements():
        if el.tag_name == 'p':
            p = el
            break
    text = p.get_text_content()
    assert '&' in text
    assert '<' in text
    assert '>' in text
    assert '"' in text
    assert 'A' in text  # &#65; and &#x41; are both 'A'


def test_nested_elements():
    """Test nested element parsing."""
    doc = parse_html('<div><p><strong>Bold <em>and italic</em></strong></p></div>')
    div = None
    for el in doc.walk_elements():
        if el.tag_name == 'div':
            div = el
            break
    assert div is not None

    p = div.children[0]
    assert isinstance(p, Element)
    assert p.tag_name == 'p'

    strong = p.children[0]
    assert isinstance(strong, Element)
    assert strong.tag_name == 'strong'


def test_comments():
    """Test HTML comment parsing."""
    doc = parse_html('<p>Hello <!-- this is a comment --> World</p>')
    p = None
    for el in doc.walk_elements():
        if el.tag_name == 'p':
            p = el
            break
    # Should have text, comment, and more text
    has_comment = any(isinstance(c, Comment) for c in p.children)
    assert has_comment


def test_auto_close():
    """Test auto-closing of <p> elements."""
    doc = parse_html('<p>First<p>Second<p>Third')
    # Should create 3 separate <p> elements
    ps = [el for el in doc.walk_elements() if el.tag_name == 'p']
    assert len(ps) == 3


def test_style_block():
    """Test that <style> content is preserved as text."""
    doc = parse_html('<html><head><style>body { color: red; }</style></head><body></body></html>')
    style = None
    for el in doc.walk_elements():
        if el.tag_name == 'style':
            style = el
            break
    assert style is not None
    text = style.get_text_content()
    assert 'color: red' in text


def test_malformed_html():
    """Test error recovery for malformed HTML."""
    # Missing closing tags
    doc = parse_html('<div><p>Hello<span>World</div>')
    assert isinstance(doc, Document)
    assert doc.body is not None

    # Stray end tags
    doc2 = parse_html('</div><p>Hello</p></span>')
    assert isinstance(doc2, Document)


def test_empty_document():
    """Test parsing an empty string."""
    doc = parse_html('')
    assert isinstance(doc, Document)


def test_text_only():
    """Test parsing plain text without tags."""
    doc = parse_html('Hello World')
    assert isinstance(doc, Document)
    text = doc.body.get_text_content() if doc.body else ''
    assert 'Hello World' in text


def test_dom_traversal():
    """Test DOM tree traversal methods."""
    doc = parse_html('''
        <html><body>
            <div id="a" class="c1">
                <p id="b" class="c1 c2">Text</p>
            </div>
        </body></html>
    ''')

    # get_element_by_id
    div = doc.get_element_by_id('a')
    assert div is not None
    assert div.tag_name == 'div'

    p = doc.get_element_by_id('b')
    assert p is not None
    assert p.tag_name == 'p'

    # get_elements_by_tag
    divs = doc.get_elements_by_tag('div')
    assert len(divs) >= 1

    # get_elements_by_class
    c1s = doc.get_elements_by_class('c1')
    assert len(c1s) >= 2


if __name__ == '__main__':
    tests = [
        test_basic_parsing,
        test_title,
        test_attributes,
        test_void_elements,
        test_character_entities,
        test_nested_elements,
        test_comments,
        test_auto_close,
        test_style_block,
        test_malformed_html,
        test_empty_document,
        test_text_only,
        test_dom_traversal,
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
            failed += 1

    print(f'\n{passed} passed, {failed} failed')
    sys.exit(1 if failed > 0 else 0)
