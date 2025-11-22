"""
Unit tests for Streamer.bot client.
Tests specific examples and edge cases for Streamer.bot API communication.
"""
import pytest
from unittest.mock import Mock, patch
import requests
from clients.streamerbot_client import StreamerbotClient


class TestStreamerbotClient:
    """Unit tests for StreamerbotClient class."""
    
    def test_message_formatting_within_limit(self):
        """Test message formatting when message is within limit."""
        client = StreamerbotClient(max_message_length=500)
        
        message = "This is a short message"
        formatted = client.format_message(message)
        
        # Should be unchanged
        assert formatted == message
        assert len(formatted) == len(message)
    
    def test_truncation_with_long_messages(self):
        """Test truncation with messages exceeding the limit."""
        client = StreamerbotClient(max_message_length=50)
        
        # Create a message longer than 50 characters
        long_message = "This is a very long message that definitely exceeds the fifty character limit"
        formatted = client.format_message(long_message)
        
        # Should be truncated to exactly 50 characters
        assert len(formatted) == 50
        # Should end with ellipsis
        assert formatted.endswith("...")
        # First 47 characters should match original
        assert long_message.startswith(formatted[:-3])
    
    def test_truncation_at_exact_boundary(self):
        """Test message at exactly the max length boundary."""
        client = StreamerbotClient(max_message_length=50)
        
        # Create message of exactly 50 characters
        exact_message = "a" * 50
        formatted = client.format_message(exact_message)
        
        # Should not be truncated
        assert formatted == exact_message
        assert len(formatted) == 50
        assert not formatted.endswith("...")
    
    def test_truncation_one_over_boundary(self):
        """Test message one character over the limit."""
        client = StreamerbotClient(max_message_length=50)
        
        # Create message of 51 characters
        over_message = "a" * 51
        formatted = client.format_message(over_message)
        
        # Should be truncated to 50 with ellipsis
        assert len(formatted) == 50
        assert formatted.endswith("...")
        assert formatted == ("a" * 47) + "..."
    
    def test_successful_delivery(self):
        """Test successful message delivery to Streamer.bot."""
        client = StreamerbotClient()
        
        # Mock successful response
        mock_response = Mock()
        mock_response.status_code = 200
        
        with patch('requests.post', return_value=mock_response) as mock_post:
            result = client.send_message("Test message")
            
            # Should return True for successful delivery
            assert result is True
            
            # Verify request was made correctly
            mock_post.assert_called_once()
            call_args = mock_post.call_args
            assert 'json' in call_args[1]
            assert call_args[1]['json']['message'] == "Test message"
            assert call_args[1]['json']['action'] == "send_chat_message"
            assert call_args[1]['json']['platform'] == "twitch"
    
    def test_successful_delivery_with_201(self):
        """Test that 201 status code is also considered successful."""
        client = StreamerbotClient()
        
        mock_response = Mock()
        mock_response.status_code = 201
        
        with patch('requests.post', return_value=mock_response):
            result = client.send_message("Test message")
            
            # Should return True for 201 status
            assert result is True
    
    def test_delivery_failure_handling(self):
        """Test delivery failure handling with non-success status codes."""
        client = StreamerbotClient()
        
        # Mock failed response
        mock_response = Mock()
        mock_response.status_code = 500
        
        with patch('requests.post', return_value=mock_response):
            result = client.send_message("Test message")
            
            # Should return False for failed delivery
            assert result is False
    
    def test_delivery_network_error(self):
        """Test handling of network errors during delivery."""
        client = StreamerbotClient()
        
        with patch('requests.post', side_effect=requests.exceptions.RequestException("Network error")):
            with pytest.raises(requests.exceptions.RequestException):
                client.send_message("Test message")
    
    def test_empty_message_rejection(self):
        """Test that empty messages are rejected."""
        client = StreamerbotClient()
        
        with pytest.raises(ValueError, match="Message cannot be empty"):
            client.send_message("")
    
    def test_whitespace_only_message(self):
        """Test handling of whitespace-only messages."""
        client = StreamerbotClient()
        
        # Whitespace message should be formatted to empty string
        formatted = client.format_message("   ")
        assert formatted == "   "
        
        # But sending it should work (it's not empty after all)
        mock_response = Mock()
        mock_response.status_code = 200
        
        with patch('requests.post', return_value=mock_response):
            result = client.send_message("   ")
            assert result is True
    
    def test_message_with_metadata(self):
        """Test sending message with additional metadata."""
        client = StreamerbotClient()
        
        mock_response = Mock()
        mock_response.status_code = 200
        
        metadata = {
            'channel': 'test_channel',
            'priority': 'high'
        }
        
        with patch('requests.post', return_value=mock_response) as mock_post:
            result = client.send_message("Test message", metadata=metadata)
            
            assert result is True
            
            # Verify metadata was included in payload
            call_args = mock_post.call_args
            payload = call_args[1]['json']
            assert payload['channel'] == 'test_channel'
            assert payload['priority'] == 'high'
            assert payload['message'] == "Test message"
    
    def test_automatic_truncation_on_send(self):
        """Test that messages are automatically truncated when sending."""
        client = StreamerbotClient(max_message_length=50)
        
        mock_response = Mock()
        mock_response.status_code = 200
        
        long_message = "This is a very long message that exceeds the limit and should be truncated"
        
        with patch('requests.post', return_value=mock_response) as mock_post:
            result = client.send_message(long_message)
            
            assert result is True
            
            # Verify the sent message was truncated
            call_args = mock_post.call_args
            sent_message = call_args[1]['json']['message']
            assert len(sent_message) == 50
            assert sent_message.endswith("...")
    
    def test_format_message_with_custom_max_length(self):
        """Test format_message with custom max_length override."""
        client = StreamerbotClient(max_message_length=500)
        
        message = "a" * 100
        
        # Use custom max_length of 50
        formatted = client.format_message(message, max_length=50)
        
        assert len(formatted) == 50
        assert formatted.endswith("...")
    
    def test_format_message_empty_string(self):
        """Test formatting empty string."""
        client = StreamerbotClient()
        
        formatted = client.format_message("")
        
        assert formatted == ""
    
    def test_configuration_from_constructor(self):
        """Test that client respects constructor parameters."""
        client = StreamerbotClient(
            webhook_url='http://custom:7474/webhook',
            max_message_length=300
        )
        
        assert client.webhook_url == 'http://custom:7474/webhook'
        assert client.max_message_length == 300
    
    def test_default_500_character_limit(self):
        """Test that default max message length is 500 characters."""
        client = StreamerbotClient()
        
        # Create message of 501 characters
        long_message = "a" * 501
        formatted = client.format_message(long_message)
        
        # Should be truncated to 500
        assert len(formatted) == 500
        assert formatted.endswith("...")
        assert formatted == ("a" * 497) + "..."
    
    def test_unicode_and_emoji_handling(self):
        """Test handling of unicode characters and emojis."""
        client = StreamerbotClient(max_message_length=50)
        
        # Message with emojis
        emoji_message = "Hello 👋 World 🌍 Test 🎉"
        formatted = client.format_message(emoji_message)
        
        # Should handle unicode correctly
        assert len(formatted) <= 50
        
        # If it needs truncation
        if len(emoji_message) > 50:
            assert formatted.endswith("...")
    
    def test_special_characters_preservation(self):
        """Test that special characters are preserved in formatting."""
        client = StreamerbotClient()
        
        special_message = "Test @user #hashtag $money & more!"
        formatted = client.format_message(special_message)
        
        # Should be unchanged
        assert formatted == special_message
    
    def test_timeout_configuration(self):
        """Test that timeout is properly configured in requests."""
        client = StreamerbotClient()
        
        mock_response = Mock()
        mock_response.status_code = 200
        
        with patch('requests.post', return_value=mock_response) as mock_post:
            client.send_message("Test")
            
            # Verify timeout was set
            call_args = mock_post.call_args
            assert call_args[1]['timeout'] == 10
