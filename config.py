"""
Configuration management for Live Transaction Inspector.
Loads configuration from environment variables with sensible defaults.
"""
import os


class Config:
    """Application configuration class."""
    
    # Flask
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
    PORT = int(os.getenv('PORT', '5000'))
    DEBUG = os.getenv('DEBUG', 'False').lower() == 'true'
    
    # Database
    DATABASE_PATH = os.getenv('DATABASE_PATH', './data/transactions.db')
    MAX_TRANSACTIONS = int(os.getenv('MAX_TRANSACTIONS', '10000'))
    
    # Ollama
    OLLAMA_API_URL = os.getenv('OLLAMA_API_URL', 'http://localhost:11434')
    OLLAMA_MODEL = os.getenv('OLLAMA_MODEL', 'llama2')
    OLLAMA_TIMEOUT = int(os.getenv('OLLAMA_TIMEOUT', '30'))
    OLLAMA_MAX_RETRIES = int(os.getenv('OLLAMA_MAX_RETRIES', '3'))
    
    # Streamer.bot
    STREAMERBOT_WEBHOOK_URL = os.getenv('STREAMERBOT_WEBHOOK_URL', 'http://localhost:7474/webhook')
    STREAMERBOT_MAX_MESSAGE_LENGTH = int(os.getenv('STREAMERBOT_MAX_MESSAGE_LENGTH', '500'))
    
    # System Prompts
    DEFAULT_SYSTEM_PROMPT = os.getenv(
        'DEFAULT_SYSTEM_PROMPT',
        'You are a helpful AI assistant for a Twitch stream. Keep responses concise and engaging.'
    )
    
    # Command Configuration
    COMMAND_PREFIX = os.getenv('COMMAND_PREFIX', '!askbot')
    
    # STT Service (Phase 2)
    STT_SERVICE_URL = os.getenv('STT_SERVICE_URL', None)  # Optional
    STT_RECONNECT_DELAY_MS = int(os.getenv('STT_RECONNECT_DELAY_MS', '5000'))
    STT_MAX_RECONNECT_ATTEMPTS = int(os.getenv('STT_MAX_RECONNECT_ATTEMPTS', '10'))
    
    # Context Management (Phase 2)
    DEFAULT_CHAT_MESSAGE_LIMIT = int(os.getenv('DEFAULT_CHAT_MESSAGE_LIMIT', '15'))
    MIN_CHAT_MESSAGE_LIMIT = 5
    MAX_CHAT_MESSAGE_LIMIT = 50
    
    DEFAULT_TRANSCRIPT_CHAR_LIMIT = int(os.getenv('DEFAULT_TRANSCRIPT_CHAR_LIMIT', '2000'))
    MIN_TRANSCRIPT_CHAR_LIMIT = 500
    MAX_TRANSCRIPT_CHAR_LIMIT = 5000
    
    CONTEXT_FLASH_DURATION_MS = int(os.getenv('CONTEXT_FLASH_DURATION_MS', '2000'))
    CONTEXT_SNAPSHOT_RETENTION_DAYS = int(os.getenv('CONTEXT_SNAPSHOT_RETENTION_DAYS', '30'))
    
    @classmethod
    def validate(cls):
        """
        Validate configuration values.
        Raises ValueError if configuration is invalid.
        """
        if cls.PORT < 1 or cls.PORT > 65535:
            raise ValueError(f"Invalid PORT: {cls.PORT}. Must be between 1 and 65535.")
        
        if cls.OLLAMA_TIMEOUT < 1:
            raise ValueError(f"Invalid OLLAMA_TIMEOUT: {cls.OLLAMA_TIMEOUT}. Must be positive.")
        
        if cls.OLLAMA_MAX_RETRIES < 0:
            raise ValueError(f"Invalid OLLAMA_MAX_RETRIES: {cls.OLLAMA_MAX_RETRIES}. Must be non-negative.")
        
        if cls.MAX_TRANSACTIONS < 1:
            raise ValueError(f"Invalid MAX_TRANSACTIONS: {cls.MAX_TRANSACTIONS}. Must be positive.")
        
        if cls.STREAMERBOT_MAX_MESSAGE_LENGTH < 1:
            raise ValueError(f"Invalid STREAMERBOT_MAX_MESSAGE_LENGTH: {cls.STREAMERBOT_MAX_MESSAGE_LENGTH}. Must be positive.")
        
        # Phase 2 validations
        if cls.STT_RECONNECT_DELAY_MS < 100:
            raise ValueError(f"Invalid STT_RECONNECT_DELAY_MS: {cls.STT_RECONNECT_DELAY_MS}. Must be at least 100ms.")
        
        if cls.STT_MAX_RECONNECT_ATTEMPTS < 0:
            raise ValueError(f"Invalid STT_MAX_RECONNECT_ATTEMPTS: {cls.STT_MAX_RECONNECT_ATTEMPTS}. Must be non-negative.")
        
        if not (cls.MIN_CHAT_MESSAGE_LIMIT <= cls.DEFAULT_CHAT_MESSAGE_LIMIT <= cls.MAX_CHAT_MESSAGE_LIMIT):
            raise ValueError(f"Invalid DEFAULT_CHAT_MESSAGE_LIMIT: {cls.DEFAULT_CHAT_MESSAGE_LIMIT}. Must be between {cls.MIN_CHAT_MESSAGE_LIMIT} and {cls.MAX_CHAT_MESSAGE_LIMIT}.")
        
        if not (cls.MIN_TRANSCRIPT_CHAR_LIMIT <= cls.DEFAULT_TRANSCRIPT_CHAR_LIMIT <= cls.MAX_TRANSCRIPT_CHAR_LIMIT):
            raise ValueError(f"Invalid DEFAULT_TRANSCRIPT_CHAR_LIMIT: {cls.DEFAULT_TRANSCRIPT_CHAR_LIMIT}. Must be between {cls.MIN_TRANSCRIPT_CHAR_LIMIT} and {cls.MAX_TRANSCRIPT_CHAR_LIMIT}.")
        
        return True
