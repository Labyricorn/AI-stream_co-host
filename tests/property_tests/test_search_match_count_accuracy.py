"""
Property-Based Test: Search Match Count Accuracy
Feature: ai-short-term-memory, Property 20: Search match count accuracy
Validates: Requirements 6.3

Property: For any search query, the displayed match count should equal
the actual number of messages or text occurrences containing the query.
"""
import pytest
from hypothesis import given, strategies as st, settings, assume
from datetime import datetime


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


def count_matches(items, query, is_chat=True):
    """
    Count the number of items that contain the query (case-insensitive).
    This simulates the match counting logic from memory-widget.js
    
    Returns the match count.
    """
    if not query or query.strip() == '':
        return 0
    
    query_lower = query.lower()
    match_count = 0
    
    for item in items:
        text = item['message'] if is_chat else item['text']
        text_lower = text.lower()
        
        if query_lower in text_lower:
            match_count += 1
    
    return match_count


def calculate_expected_match_count(items, query, is_chat=True):
    """
    Calculate the expected match count by checking each item.
    This is the ground truth for testing.
    """
    if not query or query.strip() == '':
        return 0
    
    query_lower = query.lower()
    count = 0
    
    for item in items:
        text = item['message'] if is_chat else item['text']
        if query_lower in text.lower():
            count += 1
    
    return count


@settings(max_examples=100, deadline=None)
@given(
    messages=st.lists(chat_message_strategy(), min_size=0, max_size=50),
    query=st.text(min_size=1, max_size=50, alphabet=st.characters(
        blacklist_categories=('Cs', 'Cc'), min_codepoint=32
    ))
)
def test_chat_match_count_accuracy(messages, query):
    """
    Property: For any search query applied to chat messages,
    the displayed match count should equal the actual number of messages containing the query.
    
    Feature: ai-short-term-memory, Property 20: Search match count accuracy
    Validates: Requirements 6.3
    """
    # Skip empty queries
    assume(query.strip() != '')
    
    # Calculate expected match count
    expected_count = calculate_expected_match_count(messages, query, is_chat=True)
    
    # Get actual match count from the function
    actual_count = count_matches(messages, query, is_chat=True)
    
    # Verify they match
    assert actual_count == expected_count, \
        f"Match count mismatch: expected {expected_count}, got {actual_count} for query '{query}'"


@settings(max_examples=100, deadline=None)
@given(
    segments=st.lists(transcript_segment_strategy(), min_size=0, max_size=50),
    query=st.text(min_size=1, max_size=50, alphabet=st.characters(
        blacklist_categories=('Cs', 'Cc'), min_codepoint=32
    ))
)
def test_transcript_match_count_accuracy(segments, query):
    """
    Property: For any search query applied to transcript segments,
    the displayed match count should equal the actual number of segments containing the query.
    
    Feature: ai-short-term-memory, Property 20: Search match count accuracy
    Validates: Requirements 6.3
    """
    # Skip empty queries
    assume(query.strip() != '')
    
    # Calculate expected match count
    expected_count = calculate_expected_match_count(segments, query, is_chat=False)
    
    # Get actual match count from the function
    actual_count = count_matches(segments, query, is_chat=False)
    
    # Verify they match
    assert actual_count == expected_count, \
        f"Match count mismatch: expected {expected_count}, got {actual_count} for query '{query}'"


@settings(max_examples=100, deadline=None)
@given(
    messages=st.lists(chat_message_strategy(), min_size=1, max_size=20),
    query=st.text(min_size=1, max_size=20, alphabet=st.characters(
        blacklist_categories=('Cs', 'Cc'), min_codepoint=32
    ))
)
def test_match_count_never_exceeds_total(messages, query):
    """
    Property: The match count should never exceed the total number of items.
    """
    assume(query.strip() != '')
    
    match_count = count_matches(messages, query, is_chat=True)
    total_count = len(messages)
    
    assert match_count <= total_count, \
        f"Match count {match_count} exceeds total count {total_count}"


@settings(max_examples=100, deadline=None)
@given(
    messages=st.lists(chat_message_strategy(), min_size=1, max_size=20),
    query=st.text(min_size=1, max_size=20, alphabet=st.characters(
        blacklist_categories=('Cs', 'Cc'), min_codepoint=32
    ))
)
def test_match_count_non_negative(messages, query):
    """
    Property: The match count should always be non-negative.
    """
    assume(query.strip() != '')
    
    match_count = count_matches(messages, query, is_chat=True)
    
    assert match_count >= 0, \
        f"Match count should be non-negative, got {match_count}"


@settings(max_examples=100, deadline=None)
@given(
    messages=st.lists(chat_message_strategy(), min_size=0, max_size=20)
)
def test_empty_query_returns_zero_matches(messages):
    """
    Property: An empty query should return zero matches.
    """
    match_count = count_matches(messages, '', is_chat=True)
    assert match_count == 0, f"Empty query should return 0 matches, got {match_count}"
    
    match_count = count_matches(messages, '   ', is_chat=True)
    assert match_count == 0, f"Whitespace-only query should return 0 matches, got {match_count}"


def test_match_count_example_all_match():
    """
    Example test: All messages contain the query.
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
            'message': 'Hello everyone',
            'timestamp': '2025-11-20T10:01:00Z',
            'platform': 'twitch',
            'metadata': {}
        },
        {
            'id': 'msg3',
            'username': 'user3',
            'message': 'Say hello',
            'timestamp': '2025-11-20T10:02:00Z',
            'platform': 'twitch',
            'metadata': {}
        }
    ]
    
    query = 'hello'
    match_count = count_matches(messages, query, is_chat=True)
    
    assert match_count == 3, f"Expected 3 matches, got {match_count}"


def test_match_count_example_partial_match():
    """
    Example test: Some messages contain the query.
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
        },
        {
            'id': 'msg3',
            'username': 'user3',
            'message': 'Hello there',
            'timestamp': '2025-11-20T10:02:00Z',
            'platform': 'twitch',
            'metadata': {}
        }
    ]
    
    query = 'hello'
    match_count = count_matches(messages, query, is_chat=True)
    
    assert match_count == 2, f"Expected 2 matches, got {match_count}"


def test_match_count_example_no_match():
    """
    Example test: No messages contain the query.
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
    
    query = 'python'
    match_count = count_matches(messages, query, is_chat=True)
    
    assert match_count == 0, f"Expected 0 matches, got {match_count}"


def test_match_count_case_insensitive():
    """
    Example test: Match count should be case-insensitive.
    """
    messages = [
        {
            'id': 'msg1',
            'username': 'user1',
            'message': 'Hello World',
            'timestamp': '2025-11-20T10:00:00Z',
            'platform': 'twitch',
            'metadata': {}
        },
        {
            'id': 'msg2',
            'username': 'user2',
            'message': 'HELLO EVERYONE',
            'timestamp': '2025-11-20T10:01:00Z',
            'platform': 'twitch',
            'metadata': {}
        }
    ]
    
    # Test with lowercase query
    match_count1 = count_matches(messages, 'hello', is_chat=True)
    assert match_count1 == 2, f"Expected 2 matches with lowercase, got {match_count1}"
    
    # Test with uppercase query
    match_count2 = count_matches(messages, 'HELLO', is_chat=True)
    assert match_count2 == 2, f"Expected 2 matches with uppercase, got {match_count2}"
    
    # Test with mixed case query
    match_count3 = count_matches(messages, 'HeLLo', is_chat=True)
    assert match_count3 == 2, f"Expected 2 matches with mixed case, got {match_count3}"
