"""
Streamer.bot API client for sending messages to Twitch chat.
Handles message formatting, truncation, and delivery confirmation.
"""
import logging
import requests
from typing import Dict, Optional
from config import Config

logger = logging.getLogger(__name__)


class StreamerbotClient:
    """
    HTTP client for communicating with Streamer.bot webhook API.
    
    Formats and sends messages to Streamer.bot for posting in Twitch chat,
    with automatic truncation to meet chat constraints.
    """
    
    def __init__(self, webhook_url: Optional[str] = None, 
                 max_message_length: Optional[int] = None):
        """
        Initialize Streamer.bot client with configuration.
        
        Args:
            webhook_url: Streamer.bot webhook endpoint (defaults to Config.STREAMERBOT_WEBHOOK_URL)
            max_message_length: Maximum message length (defaults to Config.STREAMERBOT_MAX_MESSAGE_LENGTH)
        """
        self.webhook_url = webhook_url or Config.STREAMERBOT_WEBHOOK_URL
        self.max_message_length = max_message_length or Config.STREAMERBOT_MAX_MESSAGE_LENGTH
    
    def format_message(self, text: str, max_length: Optional[int] = None) -> str:
        """
        Format and truncate message for Twitch chat constraints.
        
        If the message exceeds the maximum length, it will be truncated
        and an ellipsis (...) will be appended.
        
        Args:
            text: The message text to format
            max_length: Optional max length override (uses instance max_length if not provided)
            
        Returns:
            Formatted message string, truncated with ellipsis if necessary
        """
        if not text:
            logger.debug("Empty text provided for formatting")
            return ""
        
        length_limit = max_length if max_length is not None else self.max_message_length
        
        # If message fits within limit, return as-is
        if len(text) <= length_limit:
            logger.debug(f"Message fits within limit ({len(text)}/{length_limit})")
            return text
        
        # Truncate and add ellipsis
        # Reserve 3 characters for the ellipsis
        truncated = text[:length_limit - 3] + "..."
        logger.info(f"Message truncated from {len(text)} to {len(truncated)} characters")
        return truncated
    
    def send_message(self, message: str, metadata: Optional[Dict] = None) -> bool:
        """
        Send formatted message to Streamer.bot.
        
        The message will be automatically formatted and truncated before sending.
        
        Args:
            message: The message text to send
            metadata: Optional metadata dict (e.g., platform, target channel)
            
        Returns:
            True if delivery was confirmed (HTTP 200/201), False otherwise
            
        Raises:
            requests.exceptions.RequestException: For network/HTTP errors
            ValueError: If message is empty after formatting
        """
        logger.info(f"Sending message to Streamer.bot (length: {len(message)})")
        
        # Format the message (truncate if necessary)
        formatted_message = self.format_message(message)
        
        if not formatted_message:
            logger.error("Message is empty after formatting")
            raise ValueError("Message cannot be empty")
        
        # Prepare payload for Streamer.bot
        payload = {
            "action": "send_chat_message",
            "message": formatted_message,
            "platform": "twitch"
        }
        
        # Add any additional metadata
        if metadata:
            payload.update(metadata)
        
        try:
            logger.debug(f"Posting to Streamer.bot webhook: {self.webhook_url}")
            response = requests.post(
                self.webhook_url,
                json=payload,
                timeout=10
            )
            
            # Consider 200 and 201 as successful delivery
            success = response.status_code in (200, 201)
            if success:
                logger.info(f"Message delivered successfully to Streamer.bot (status: {response.status_code})")
            else:
                logger.warning(f"Streamer.bot returned non-success status: {response.status_code}")
            return success
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to send message to Streamer.bot: {e}", exc_info=True)
            # Re-raise to allow caller to handle
            raise
