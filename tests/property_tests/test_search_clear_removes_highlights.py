"""
Property-Based Test: Search Clear Removes Highlights
Feature: ai-short-term-memory, Property 21: Search clear removes highlights
Validates: Requirements 6.4

Property: For any search state with highlighted results,
clearing the search should result in no highlighted entries.
"""
import pytest
from hypothesis import given, strategies as st, settings, assume
from datetime import datetime
import re


# Strategy for generating chat messages
@st.composite
def chat_message_strategy(draw):
    """Generate a valid chat message object."""
    return {
        'id': draw(st.uuids()).hex,
        'username': draw(st.text(min_size=1, max_size=50, alphabet=st.characters(
            blacklist_categories=('Cs', 'Cc'), min_codepoint=32
        ))),
        'message': draw(st.text(min_size=1, max_size=500, alphabet=st.characters(
            blacklist_categories=('Cs', 'Cc'), min_codepoint=32
        ))),
        'timestamp': draw(st.datetimes(
            min_value=datetime(2020, 1, 1),
            max_value=datetime(2030, 12, 31)
        )).isoformat(),
        'platform': draw(st.sampled_from(['twitch', 'youtube', 'discord'])),
        'metadata': {}
    }


# Strategy for generating transcript segments
@st.composite
def transcript_segment_strategy(draw):
    """Generate a valid transcript segment object."""
    return {
        'id': draw(st.uuids()).hex,
        'text': draw(st.text(min_size=1, max_size=500, alphabet=st.characters(
            blacklist_categories=('Cs', 'Cc'), min_codepoint=32
        ))),
        'timestamp': draw(st.datetimes(
            min_value=datetime(2020, 1, 1),
            max_value=datetime(2030, 12, 31)
        )).isoformat(),
        'confidence': draw(st.floats(min_value=0.0, max_value=1.0)),
        'speaker': draw(st.text(max_size=50))
    }


def escape_regex(text):
    """Escape regex special characters."""
    return re.escape(text)


def apply_search_highlighting(text, query):
    """
    Apply search highlighting to text.
    Returns the highlighted HTML.
    """
    if not query or query.strip() == '':
        return text
    
    text_lower = text.lower()
    query_lower = query.lower()
    
    if query_lower in text_lower:
        # Apply highlighting
        regex = re.compile(f'({escape_regex(query)})', re.IGNORECASE)
        highlighted = regex.sub(r'<mark>\1</mark>', text)
        return highlighted
    
    return text


def clear_highlights(highlighted_text):
    """
    Remove all <mark> tags from highlighted text.
    This simulates the clearHighlights function from memory-widget.js
    """
    # Remove all <mark> and </mark> tags
    cleared = highlighted_text.replace('<mark>', '').replace('</mark>', '')
    return cleared


def has_highlights(text):
    """
    Check if text contains any <mark> tags.
    """
    return '<mark>' in text or '</mark>' in text


@settings(max_examples=100, deadline=None)
@given(
    messages=st.lists(chat_message_strategy(), min_size=1, max_size=20),
    query=st.text(min_size=1, max_size=50, alphabet=st.characters(
        blacklist_categories=('Cs', 'Cc'), min_codepoint=32
    ))
)
def test_chat_clear_removes_all_highlights(messages, query):
    """
    Property: For any search state with highlighted chat messages,
    clearing the search should result in no highlighted entries.
    
    Feature: ai-short-term-memory, Property 21: Search clear removes highlights
    Validates: Requirements 6.4
    """
    # Skip empty queries
    assume(query.strip() != '')
    
    # Apply highlighting to all messages
    highlighted_messages = []
    for message in messages:
        text = message['message']
        highlighted = apply_search_highlighting(text, query)
        highlighted_messages.append(highlighted)
    
    # Clear highlights
    cleared_messages = [clear_highlights(h) for h in highlighted_messages]
    
    # Verify no highlights remain
    for i, cleared in enumerate(cleared_messages):
        assert not has_highlights(cleared), \
            f"Message {i} still has highlights after clearing: '{cleared}'"


@settings(max_examples=100, deadline=None)
@given(
    segments=st.lists(transcript_segment_strategy(), min_size=1, max_size=20),
    query=st.text(min_size=1, max_size=50, alphabet=st.characters(
        blacklist_categories=('Cs', 'Cc'), min_codepoint=32
    ))
)
def test_transcript_clear_removes_all_highlights(segments, query):
    """
    Property: For any search state with highlighted transcript segments,
    clearing the search should result in no highlighted entries.
    
    Feature: ai-short-term-memory, Property 21: Search clear removes highlights
    Validates: Requirements 6.4
    """
    # Skip empty queries
    assume(query.strip() != '')
    
    # Apply highlighting to all segments
    highlighted_segments = []
    for segment in segments:
        text = segment['text']
        highlighted = apply_search_highlighting(text, query)
        highlighted_segments.append(highlighted)
    
    # Clear highlights
    cleared_segments = [clear_highlights(h) for h in highlighted_segments]
    
    # Verify no highlights remain
    for i, cleared in enumerate(cleared_segments):
        assert not has_highlights(cleared), \
            f"Segment {i} still has highlights after clearing: '{cleared}'"


@settings(max_examples=100, deadline=None)
@given(
    messages=st.lists(chat_message_strategy(), min_size=1, max_size=20),
    query=st.text(min_size=1, max_size=50, alphabet=st.characters(
        blacklist_categories=('Cs', 'Cc'), min_codepoint=32
    ))
)
def test_clear_preserves_original_text(messages, query):
    """
    Property: Clearing highlights should preserve the original text content.
    The text after clearing should match the original text.
    """
    # Skip empty queries
    assume(query.strip() != '')
    
    for message in messages:
        original_text = message['message']
        
        # Apply highlighting
        highlighted = apply_search_highlighting(original_text, query)
        
        # Clear highlights
        cleared = clear_highlights(highlighted)
        
        # Verify the cleared text matches the original
        assert cleared == original_text, \
            f"Cleared text doesn't match original: '{cleared}' != '{original_text}'"


@settings(max_examples=100, deadline=None)
@given(
    messages=st.lists(chat_message_strategy(), min_size=1, max_size=20),
    query=st.text(min_size=1, max_size=50, alphabet=st.characters(
        blacklist_categories=('Cs', 'Cc'), min_codepoint=32
    ))
)
def test_clear_is_idempotent(messages, query):
    """
    Property: Clearing highlights multiple times should have the same effect as clearing once.
    """
    # Skip empty queries
    assume(query.strip() != '')
    
    for message in messages:
        text = message['message']
        
        # Apply highlighting
        highlighted = apply_search_highlighting(text, query)
        
        # Clear once
        cleared_once = clear_highlights(highlighted)
        
        # Clear again
        cleared_twice = clear_highlights(cleared_once)
        
        # Should be the same
        assert cleared_once == cleared_twice, \
            "Clearing twice should produce the same result as clearing once"


@settings(max_examples=100, deadline=None)
@given(
    text=st.text(min_size=1, max_size=500, alphabet=st.characters(
        blacklist_categories=('Cs', 'Cc'), min_codepoint=32
    ))
)
def test_clear_on_unhighlighted_text_is_noop(text):
    """
    Property: Clearing highlights on text that has no highlights should be a no-op.
    """
    # Text with no highlights
    cleared = clear_highlights(text)
    
    # Should be unchanged
    assert cleared == text, \
        "Clearing unhighlighted text should not change it"


def test_clear_highlights_example():
    """
    Example test: Verify that clearing removes all <mark> tags.
    """
    highlighted_text = "Hello <mark>world</mark>, this is a <mark>test</mark>"
    cleared = clear_highlights(highlighted_text)
    
    assert cleared == "Hello world, this is a test", \
        f"Expected 'Hello world, this is a test', got '{cleared}'"
    assert not has_highlights(cleared), \
        "Cleared text should not have any highlights"


def test_clear_highlights_nested_marks():
    """
    Example test: Verify that clearing handles nested or malformed marks.
    """
    # This shouldn't happen in practice, but test robustness
    highlighted_text = "Hello <mark>world<mark> test</mark></mark>"
    cleared = clear_highlights(highlighted_text)
    
    # Should remove all <mark> and </mark> tags
    assert '<mark>' not in cleared, "Should remove all <mark> tags"
    assert '</mark>' not in cleared, "Should remove all </mark> tags"


def test_clear_highlights_multiple_matches():
    """
    Example test: Verify clearing works with multiple matches in one text.
    """
    highlighted_text = "<mark>test</mark> this <mark>test</mark> and <mark>test</mark> again"
    cleared = clear_highlights(highlighted_text)
    
    assert cleared == "test this test and test again", \
        f"Expected 'test this test and test again', got '{cleared}'"
    assert not has_highlights(cleared), \
        "Cleared text should not have any highlights"


def test_clear_highlights_empty_string():
    """
    Example test: Clearing an empty string should return an empty string.
    """
    cleared = clear_highlights("")
    assert cleared == "", "Clearing empty string should return empty string"


def test_clear_highlights_no_marks():
    """
    Example test: Clearing text with no marks should return the same text.
    """
    text = "Hello world, no highlights here"
    cleared = clear_highlights(text)
    
    assert cleared == text, "Text without highlights should be unchanged"


def test_search_then_clear_workflow():
    """
    Example test: Simulate the full workflow of searching and then clearing.
    """
    messages = [
        {'id': 'msg1', 'message': 'Hello world'},
        {'id': 'msg2', 'message': 'Goodbye world'},
        {'id': 'msg3', 'message': 'Test message'}
    ]
    
    query = 'world'
    
    # Step 1: Apply search highlighting
    highlighted = [apply_search_highlighting(msg['message'], query) for msg in messages]
    
    # Verify some messages are highlighted
    assert has_highlights(highlighted[0]), "First message should be highlighted"
    assert has_highlights(highlighted[1]), "Second message should be highlighted"
    assert not has_highlights(highlighted[2]), "Third message should not be highlighted"
    
    # Step 2: Clear highlights
    cleared = [clear_highlights(h) for h in highlighted]
    
    # Verify no highlights remain
    for i, c in enumerate(cleared):
        assert not has_highlights(c), f"Message {i} should not have highlights after clearing"
    
    # Verify original text is preserved
    for i, msg in enumerate(messages):
        assert cleared[i] == msg['message'], \
            f"Message {i} text should match original after clearing"
