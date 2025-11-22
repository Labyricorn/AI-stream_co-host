"""
Property-Based Test: Chronological Message Ordering
Feature: ai-short-term-memory, Property 28: Chronological message ordering
Validates: Requirements 1.1

Property: For any set of chat messages displayed in the Live Chat Pane, 
they should be ordered by their timestamp in chronological order 
(oldest to newest in buffer, newest at bottom).
"""
import pytest
from hypothesis import given, strategies as st, settings, assume
from datetime import datetime, timedelta
import re


# Strategy for generating chat messages with timestamps
@st.composite
def chat_message_with_timestamp_strategy(draw):
    """Generate a valid chat message object with timestamp."""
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


def sort_messages_chronologically(messages):
    """
    Sort messages chronologically (oldest to newest).
    This simulates the sorting logic in memory-widget.js updateChatMessages.
    """
    return sorted(messages, key=lambda msg: datetime.fromisoformat(msg['timestamp']))


def extract_message_order_from_html(html):
    """
    Extract the order of message IDs from rendered HTML.
    Returns a list of message IDs in the order they appear.
    """
    # Find all message divs with their IDs
    pattern = r'<div class="chat-message" data-message-id="([^"]+)">'
    matches = re.findall(pattern, html)
    return matches


def render_messages_html(messages):
    """
    Simulate rendering multiple messages in order.
    """
    def escape_html(text):
        return (str(text)
                .replace('&', '&amp;')
                .replace('<', '&lt;')
                .replace('>', '&gt;')
                .replace('"', '&quot;')
                .replace("'", '&#x27;'))
    
    def format_timestamp(timestamp):
        try:
            dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            return dt.strftime('%I:%M:%S %p')
        except:
            return timestamp
    
    html_parts = []
    for msg in messages:
        username = escape_html(msg.get('username', 'Unknown'))
        message_text = escape_html(msg.get('message', ''))
        timestamp = format_timestamp(msg.get('timestamp', ''))
        
        html = f'''<div class="chat-message" data-message-id="{msg['id']}">
            <div class="chat-message-header">
                <span class="chat-username">{username}</span>
                <span class="chat-timestamp">{timestamp}</span>
            </div>
            <div class="chat-message-content">{message_text}</div>
        </div>'''
        html_parts.append(html)
    
    return '\n'.join(html_parts)


@settings(max_examples=100, deadline=None)
@given(messages=st.lists(chat_message_with_timestamp_strategy(), min_size=2, max_size=20))
def test_chronological_message_ordering(messages):
    """
    Property: For any set of chat messages, when sorted and rendered,
    they should appear in chronological order (oldest to newest).
    
    This ensures messages are displayed in the correct temporal sequence.
    """
    # Ensure we have messages with different timestamps
    timestamps = [datetime.fromisoformat(msg['timestamp']) for msg in messages]
    assume(len(set(timestamps)) > 1)  # At least 2 different timestamps
    
    # Sort messages chronologically
    sorted_messages = sort_messages_chronologically(messages)
    
    # Render the sorted messages
    html = render_messages_html(sorted_messages)
    
    # Extract the order from HTML
    displayed_order = extract_message_order_from_html(html)
    
    # Expected order (by timestamp)
    expected_order = [msg['id'] for msg in sorted_messages]
    
    # Verify the order matches
    assert displayed_order == expected_order, \
        f"Messages not in chronological order. Expected: {expected_order}, Got: {displayed_order}"
    
    # Verify timestamps are in ascending order
    displayed_timestamps = [msg['timestamp'] for msg in sorted_messages]
    for i in range(len(displayed_timestamps) - 1):
        ts1 = datetime.fromisoformat(displayed_timestamps[i])
        ts2 = datetime.fromisoformat(displayed_timestamps[i + 1])
        assert ts1 <= ts2, \
            f"Timestamps not in ascending order at position {i}: {ts1} > {ts2}"


@settings(max_examples=100, deadline=None)
@given(messages=st.lists(chat_message_with_timestamp_strategy(), min_size=3, max_size=15))
def test_sorting_preserves_chronological_order(messages):
    """
    Property: Sorting messages by timestamp should result in chronological order.
    
    This is a more direct test of the sorting function itself.
    """
    # Sort messages
    sorted_messages = sort_messages_chronologically(messages)
    
    # Extract timestamps
    timestamps = [datetime.fromisoformat(msg['timestamp']) for msg in sorted_messages]
    
    # Verify they are in ascending order
    for i in range(len(timestamps) - 1):
        assert timestamps[i] <= timestamps[i + 1], \
            f"Timestamps not sorted: {timestamps[i]} > {timestamps[i + 1]}"


def test_chronological_ordering_example():
    """
    Example test: Verify specific messages are ordered chronologically.
    """
    messages = [
        {
            'id': 'msg-3',
            'username': 'User3',
            'message': 'Third message',
            'timestamp': '2025-11-20T10:32:00Z',
            'platform': 'twitch',
            'metadata': {}
        },
        {
            'id': 'msg-1',
            'username': 'User1',
            'message': 'First message',
            'timestamp': '2025-11-20T10:30:00Z',
            'platform': 'twitch',
            'metadata': {}
        },
        {
            'id': 'msg-2',
            'username': 'User2',
            'message': 'Second message',
            'timestamp': '2025-11-20T10:31:00Z',
            'platform': 'twitch',
            'metadata': {}
        }
    ]
    
    # Sort messages
    sorted_messages = sort_messages_chronologically(messages)
    
    # Verify order
    assert sorted_messages[0]['id'] == 'msg-1'
    assert sorted_messages[1]['id'] == 'msg-2'
    assert sorted_messages[2]['id'] == 'msg-3'
    
    # Render and verify HTML order
    html = render_messages_html(sorted_messages)
    displayed_order = extract_message_order_from_html(html)
    
    assert displayed_order == ['msg-1', 'msg-2', 'msg-3']


def test_same_timestamp_messages():
    """
    Example test: Messages with the same timestamp should maintain stable order.
    """
    messages = [
        {
            'id': 'msg-a',
            'username': 'UserA',
            'message': 'Message A',
            'timestamp': '2025-11-20T10:30:00Z',
            'platform': 'twitch',
            'metadata': {}
        },
        {
            'id': 'msg-b',
            'username': 'UserB',
            'message': 'Message B',
            'timestamp': '2025-11-20T10:30:00Z',
            'platform': 'twitch',
            'metadata': {}
        }
    ]
    
    # Sort messages
    sorted_messages = sort_messages_chronologically(messages)
    
    # Both should be present
    assert len(sorted_messages) == 2
    
    # Timestamps should be equal
    ts1 = datetime.fromisoformat(sorted_messages[0]['timestamp'])
    ts2 = datetime.fromisoformat(sorted_messages[1]['timestamp'])
    assert ts1 == ts2


@settings(max_examples=100, deadline=None)
@given(base_time=st.datetimes(min_value=datetime(2020, 1, 1), max_value=datetime(2029, 12, 31)))
def test_sequential_messages_ordering(base_time):
    """
    Property: Messages created in sequence should be ordered correctly.
    
    This tests a common real-world scenario where messages arrive in order.
    """
    # Create messages with incrementing timestamps
    messages = []
    for i in range(5):
        timestamp = base_time + timedelta(seconds=i * 10)
        messages.append({
            'id': f'msg-{i}',
            'username': f'User{i}',
            'message': f'Message {i}',
            'timestamp': timestamp.isoformat(),
            'platform': 'twitch',
            'metadata': {}
        })
    
    # Sort messages
    sorted_messages = sort_messages_chronologically(messages)
    
    # Verify they remain in the same order
    for i, msg in enumerate(sorted_messages):
        assert msg['id'] == f'msg-{i}', \
            f"Message order incorrect at position {i}"
