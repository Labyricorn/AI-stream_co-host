"""
Property-based tests for message truncation.
Tests that messages exceeding the maximum length are properly truncated with ellipsis.
"""
from hypothesis import given, strategies as st, settings

from clients.streamerbot_client import StreamerbotClient


# Feature: live-transaction-inspector, Property 27: Message truncation
@given(
    message=st.text(min_size=1, max_size=2000),
    max_length=st.integers(min_value=10, max_value=1000)
)
@settings(max_examples=100)
def test_message_truncation_property(message, max_length):
    """
    Property 27: Message truncation
    
    For any AI response that when formatted exceeds the maximum character length,
    the outbound message should be truncated to the maximum length with an ellipsis appended.
    
    Validates: Requirements 12.2
    """
    client = StreamerbotClient(max_message_length=max_length)
    
    formatted = client.format_message(message, max_length=max_length)
    
    # Property 1: Formatted message should never exceed max_length
    assert len(formatted) <= max_length, \
        f"Formatted message length {len(formatted)} exceeds max_length {max_length}"
    
    # Property 2: If original message fits, it should be unchanged
    if len(message) <= max_length:
        assert formatted == message, \
            "Message that fits within limit should not be modified"
    
    # Property 3: If original message exceeds limit, it should be truncated with ellipsis
    if len(message) > max_length:
        assert formatted.endswith("..."), \
            "Truncated message should end with ellipsis"
        assert len(formatted) == max_length, \
            f"Truncated message should be exactly max_length ({max_length}), got {len(formatted)}"
        # The truncated part (without ellipsis) should be a prefix of the original
        truncated_content = formatted[:-3]  # Remove the "..."
        assert message.startswith(truncated_content), \
            "Truncated content should be a prefix of the original message"


@given(message=st.text(min_size=501, max_size=2000))
@settings(max_examples=100)
def test_message_truncation_default_500_chars(message):
    """
    Test that messages exceeding 500 characters (default) are truncated correctly.
    
    This tests the specific requirement that messages should be truncated at 500 characters.
    
    Validates: Requirements 12.2
    """
    client = StreamerbotClient(max_message_length=500)
    
    formatted = client.format_message(message)
    
    # Should be truncated to exactly 500 characters
    assert len(formatted) == 500, \
        f"Message should be truncated to 500 characters, got {len(formatted)}"
    
    # Should end with ellipsis
    assert formatted.endswith("..."), \
        "Truncated message should end with ellipsis"
    
    # First 497 characters should match original
    assert message.startswith(formatted[:-3]), \
        "Truncated content should match beginning of original message"


@given(message=st.text(max_size=500))
@settings(max_examples=100)
def test_message_no_truncation_when_within_limit(message):
    """
    Test that messages within the limit are not modified.
    
    Validates: Requirements 12.2
    """
    client = StreamerbotClient(max_message_length=500)
    
    formatted = client.format_message(message)
    
    # Should be unchanged
    assert formatted == message, \
        "Message within limit should not be modified"
    
    # Should not have ellipsis added
    if len(message) < 497:  # Only check if there's room before the potential ellipsis
        assert not formatted.endswith("...") or message.endswith("..."), \
            "Ellipsis should not be added to messages within limit"


@given(message=st.text(min_size=1, max_size=100))
@settings(max_examples=100)
def test_empty_and_short_messages(message):
    """
    Test that short messages are handled correctly.
    
    Validates: Requirements 12.2
    """
    client = StreamerbotClient(max_message_length=500)
    
    formatted = client.format_message(message)
    
    # Short messages should be unchanged
    assert formatted == message, \
        "Short messages should not be modified"
    
    # Length should be preserved
    assert len(formatted) == len(message), \
        "Length should be preserved for short messages"
