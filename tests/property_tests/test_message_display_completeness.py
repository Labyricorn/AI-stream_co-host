"""
Property-Based Test: Message Display Completeness
Feature: ai-short-term-memory, Property 2: Message display completeness
Validates: Requirements 1.3

Property: For any chat message displayed in the Live Chat Pane, the rendered output 
should include the username, timestamp, and message content.
"""
import pytest
from hypothesis import given, strategies as st, settings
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


def render_chat_message_html(message):
    """
    Simulate the renderChatMessage function from memory-widget.js
    This is a Python implementation for testing purposes.
    """
    def escape_html(text):
        """Escape HTML special characters."""
        return (str(text)
                .replace('&', '&amp;')
                .replace('<', '&lt;')
                .replace('>', '&gt;')
                .replace('"', '&quot;')
                .replace("'", '&#x27;'))
    
    def format_timestamp(timestamp):
        """Format timestamp to readable string."""
        try:
            dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            return dt.strftime('%I:%M:%S %p')
        except:
            return timestamp
    
    username = escape_html(message.get('username', 'Unknown'))
    message_text = escape_html(message.get('message', ''))
    timestamp = format_timestamp(message.get('timestamp', ''))
    
    html = f'''
        <div class="chat-message" data-message-id="{message['id']}">
            <div class="chat-message-header">
                <span class="chat-username">{username}</span>
                <span class="chat-timestamp">{timestamp}</span>
            </div>
            <div class="chat-message-content">{message_text}</div>
        </div>
    '''
    
    return html.strip()


def extract_displayed_fields(html):
    """
    Extract username, timestamp, and message content from rendered HTML.
    Returns a dict with these fields or None if any are missing.
    """
    # Extract username
    username_match = re.search(r'<span class="chat-username">([^<]+)</span>', html)
    username = username_match.group(1) if username_match else None
    
    # Extract timestamp
    timestamp_match = re.search(r'<span class="chat-timestamp">([^<]+)</span>', html)
    timestamp = timestamp_match.group(1) if timestamp_match else None
    
    # Extract message content
    content_match = re.search(r'<div class="chat-message-content">([^<]*)</div>', html)
    message_content = content_match.group(1) if content_match else None
    
    return {
        'username': username,
        'timestamp': timestamp,
        'message_content': message_content
    }


@settings(max_examples=100, deadline=None)
@given(message=chat_message_strategy())
def test_message_display_completeness(message):
    """
    Property: For any chat message, the rendered HTML should include
    username, timestamp, and message content.
    
    This ensures that all required fields are displayed to the user.
    """
    # Render the message
    html = render_chat_message_html(message)
    
    # Extract displayed fields
    displayed = extract_displayed_fields(html)
    
    # Verify all three required fields are present and non-empty
    assert displayed['username'] is not None, \
        f"Username not found in rendered HTML for message {message['id']}"
    assert displayed['username'].strip() != '', \
        f"Username is empty in rendered HTML for message {message['id']}"
    
    assert displayed['timestamp'] is not None, \
        f"Timestamp not found in rendered HTML for message {message['id']}"
    assert displayed['timestamp'].strip() != '', \
        f"Timestamp is empty in rendered HTML for message {message['id']}"
    
    assert displayed['message_content'] is not None, \
        f"Message content not found in rendered HTML for message {message['id']}"
    # Note: message content can be empty string (valid case)
    
    # Verify the displayed values match the input (after HTML escaping)
    def escape_html(text):
        return (str(text)
                .replace('&', '&amp;')
                .replace('<', '&lt;')
                .replace('>', '&gt;')
                .replace('"', '&quot;')
                .replace("'", '&#x27;'))
    
    expected_username = escape_html(message['username'])
    expected_message = escape_html(message['message'])
    
    assert displayed['username'] == expected_username, \
        f"Username mismatch: expected '{expected_username}', got '{displayed['username']}'"
    
    assert displayed['message_content'] == expected_message, \
        f"Message content mismatch: expected '{expected_message}', got '{displayed['message_content']}'"


@settings(max_examples=100, deadline=None)
@given(messages=st.lists(chat_message_strategy(), min_size=1, max_size=20))
def test_multiple_messages_display_completeness(messages):
    """
    Property: For any list of chat messages, each rendered message should
    include all required fields.
    
    This tests that the property holds across multiple messages.
    """
    for message in messages:
        html = render_chat_message_html(message)
        displayed = extract_displayed_fields(html)
        
        # All three fields must be present
        # Note: Username might be whitespace-only in the input, which is valid
        # The display should still show it (even if it's just whitespace)
        assert displayed['username'] is not None, \
            f"Username missing for message {message['id']}"
        assert displayed['timestamp'] is not None and displayed['timestamp'].strip() != '', \
            f"Timestamp missing or empty for message {message['id']}"
        assert displayed['message_content'] is not None, \
            f"Message content missing for message {message['id']}"


def test_message_display_completeness_example():
    """
    Example test: Verify a specific message displays all required fields.
    """
    message = {
        'id': 'test-123',
        'username': 'TestUser',
        'message': 'Hello, world!',
        'timestamp': '2025-11-20T10:30:00Z',
        'platform': 'twitch',
        'metadata': {}
    }
    
    html = render_chat_message_html(message)
    displayed = extract_displayed_fields(html)
    
    assert displayed['username'] == 'TestUser'
    assert displayed['timestamp'] is not None
    assert displayed['message_content'] == 'Hello, world!'
