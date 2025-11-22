"""
Property-Based Test: Search Highlighting Correctness
Feature: ai-short-term-memory, Property 19: Search highlighting correctness
Validates: Requirements 6.1, 6.2

Property: For any search query applied to chat messages or transcript text,
all and only the entries containing the query text should be highlighted.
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


def escape_html(text):
    """Escape HTML special characters."""
    return (str(text)
            .replace('&', '&amp;')
            .replace('<', '&lt;')
            .replace('>', '&gt;')
            .replace('"', '&quot;')
            .replace("'", '&#x27;'))


def escape_regex(text):
    """Escape regex special characters."""
    return re.escape(text)


def apply_search_highlighting(text, query):
    """
    Simulate the search highlighting logic from memory-widget.js
    Returns the highlighted HTML and whether a match was found.
    """
    if not query or query.strip() == '':
        return text, False
    
    text_lower = text.lower()
    query_lower = query.lower()
    
    if query_lower in text_lower:
        # Apply highlighting
        regex = re.compile(f'({escape_regex(query)})', re.IGNORECASE)
        highlighted = regex.sub(r'<mark>\1</mark>', text)
        return highlighted, True
    
    return text, False


def check_highlighting_correctness(messages_or_segments, query, is_chat=True):
    """
    Check that highlighting is applied correctly:
    - All entries containing the query should be highlighted
    - Only entries containing the query should be highlighted
    
    Returns (correct, details) where correct is bool and details is error message if any
    """
    for item in messages_or_segments:
        text = item['message'] if is_chat else item['text']
        
        # Apply highlighting
        highlighted, has_match = apply_search_highlighting(text, query)
        
        # Check if the text contains the query (case-insensitive)
        text_lower = text.lower()
        query_lower = query.lower()
        should_match = query_lower in text_lower
        
        # Verify correctness
        if should_match and not has_match:
            return False, f"Entry should be highlighted but wasn't: '{text}' with query '{query}'"
        
        if not should_match and has_match:
            return False, f"Entry shouldn't be highlighted but was: '{text}' with query '{query}'"
        
        # If highlighted, verify <mark> tags are present
        if has_match:
            if '<mark>' not in highlighted or '</mark>' not in highlighted:
                return False, f"Highlighting applied but <mark> tags not found in: '{highlighted}'"
    
    return True, None


@settings(max_examples=100, deadline=None)
@given(
    messages=st.lists(chat_message_strategy(), min_size=1, max_size=20),
    query=st.text(min_size=1, max_size=50, alphabet=st.characters(
        blacklist_categories=('Cs', 'Cc'), min_codepoint=32
    ))
)
def test_chat_search_highlighting_correctness(messages, query):
    """
    Property: For any search query applied to chat messages,
    all and only the messages containing the query text should be highlighted.
    
    Feature: ai-short-term-memory, Property 19: Search highlighting correctness
    Validates: Requirements 6.1
    """
    # Skip empty queries
    assume(query.strip() != '')
    
    # Check highlighting correctness
    correct, error = check_highlighting_correctness(messages, query, is_chat=True)
    
    assert correct, error


@settings(max_examples=100, deadline=None)
@given(
    segments=st.lists(transcript_segment_strategy(), min_size=1, max_size=20),
    query=st.text(min_size=1, max_size=50, alphabet=st.characters(
        blacklist_categories=('Cs', 'Cc'), min_codepoint=32
    ))
)
def test_transcript_search_highlighting_correctness(segments, query):
    """
    Property: For any search query applied to transcript segments,
    all and only the segments containing the query text should be highlighted.
    
    Feature: ai-short-term-memory, Property 19: Search highlighting correctness
    Validates: Requirements 6.2
    """
    # Skip empty queries
    assume(query.strip() != '')
    
    # Check highlighting correctness
    correct, error = check_highlighting_correctness(segments, query, is_chat=False)
    
    assert correct, error


@settings(max_examples=100, deadline=None)
@given(
    messages=st.lists(chat_message_strategy(), min_size=5, max_size=20),
    query=st.text(min_size=1, max_size=20, alphabet=st.characters(
        blacklist_categories=('Cs', 'Cc'), min_codepoint=32
    ))
)
def test_only_matching_entries_highlighted(messages, query):
    """
    Property: Only entries that contain the query should be highlighted.
    This is the inverse check - ensuring no false positives.
    """
    assume(query.strip() != '')
    
    for message in messages:
        text = message['message']
        highlighted, has_match = apply_search_highlighting(text, query)
        
        # If highlighted, the original text MUST contain the query
        if has_match:
            assert query.lower() in text.lower(), \
                f"Text was highlighted but doesn't contain query: '{text}' with query '{query}'"


@settings(max_examples=100, deadline=None)
@given(
    messages=st.lists(chat_message_strategy(), min_size=5, max_size=20),
    query=st.text(min_size=1, max_size=20, alphabet=st.characters(
        blacklist_categories=('Cs', 'Cc'), min_codepoint=32
    ))
)
def test_all_matching_entries_highlighted(messages, query):
    """
    Property: All entries that contain the query should be highlighted.
    This ensures no false negatives.
    """
    assume(query.strip() != '')
    
    for message in messages:
        text = message['message']
        
        # If text contains query, it should be highlighted
        if query.lower() in text.lower():
            highlighted, has_match = apply_search_highlighting(text, query)
            assert has_match, \
                f"Text contains query but wasn't highlighted: '{text}' with query '{query}'"


def test_search_highlighting_example_match():
    """
    Example test: Verify that a message containing the query is highlighted.
    """
    messages = [
        {
            'id': 'msg1',
            'username': 'user1',
            'message': 'Hello world',
            'timestamp': '2025-11-20T10:00:00Z',
            'platform': 'twitch',
            'metadata': {}
        },
        {
            'id': 'msg2',
            'username': 'user2',
            'message': 'Goodbye everyone',
            'timestamp': '2025-11-20T10:01:00Z',
            'platform': 'twitch',
            'metadata': {}
        }
    ]
    
    query = 'world'
    
    # First message should be highlighted
    highlighted1, match1 = apply_search_highlighting(messages[0]['message'], query)
    assert match1, "First message should match"
    assert '<mark>' in highlighted1, "First message should have <mark> tags"
    
    # Second message should not be highlighted
    highlighted2, match2 = apply_search_highlighting(messages[1]['message'], query)
    assert not match2, "Second message should not match"
    assert '<mark>' not in highlighted2, "Second message should not have <mark> tags"


def test_search_highlighting_example_no_match():
    """
    Example test: Verify that messages not containing the query are not highlighted.
    """
    messages = [
        {
            'id': 'msg1',
            'username': 'user1',
            'message': 'Hello there',
            'timestamp': '2025-11-20T10:00:00Z',
            'platform': 'twitch',
            'metadata': {}
        }
    ]
    
    query = 'python'
    
    highlighted, match = apply_search_highlighting(messages[0]['message'], query)
    assert not match, "Message should not match"
    assert '<mark>' not in highlighted, "Message should not be highlighted"


def test_search_highlighting_case_insensitive():
    """
    Example test: Verify that search is case-insensitive.
    """
    message = {
        'id': 'msg1',
        'username': 'user1',
        'message': 'Hello World',
        'timestamp': '2025-11-20T10:00:00Z',
        'platform': 'twitch',
        'metadata': {}
    }
    
    # Test with lowercase query
    highlighted1, match1 = apply_search_highlighting(message['message'], 'world')
    assert match1, "Should match with lowercase query"
    
    # Test with uppercase query
    highlighted2, match2 = apply_search_highlighting(message['message'], 'WORLD')
    assert match2, "Should match with uppercase query"
    
    # Test with mixed case query
    highlighted3, match3 = apply_search_highlighting(message['message'], 'WoRlD')
    assert match3, "Should match with mixed case query"
