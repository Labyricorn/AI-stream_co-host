"""
Context data models for AI Short-Term Memory Widget.
Represents chat messages, transcript segments, context snapshots, and configuration.
"""
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import List, Optional, Dict, Any
import json


@dataclass
class ChatMessage:
    """
    Represents a single chat message in the context window.
    """
    id: str  # UUID
    username: str
    message: str
    timestamp: datetime
    platform: str  # 'twitch', 'youtube', etc.
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        data = asdict(self)
        data['timestamp'] = self.timestamp.isoformat()
        data['created_at'] = self.created_at.isoformat()
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ChatMessage':
        """Create ChatMessage from dictionary."""
        parsed_data = data.copy()
        
        if isinstance(parsed_data.get('timestamp'), str):
            parsed_data['timestamp'] = datetime.fromisoformat(parsed_data['timestamp'])
        
        if isinstance(parsed_data.get('created_at'), str):
            parsed_data['created_at'] = datetime.fromisoformat(parsed_data['created_at'])
        
        if isinstance(parsed_data.get('metadata'), str):
            parsed_data['metadata'] = json.loads(parsed_data['metadata'])
        
        return cls(**parsed_data)


@dataclass
class TranscriptSegment:
    """
    Represents a segment of speech-to-text transcript.
    """
    id: str  # UUID
    text: str
    timestamp: datetime
    confidence: float = 0.0  # STT confidence score (0.0-1.0)
    speaker: Optional[str] = None  # Optional speaker identification
    created_at: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        data = asdict(self)
        data['timestamp'] = self.timestamp.isoformat()
        data['created_at'] = self.created_at.isoformat()
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TranscriptSegment':
        """Create TranscriptSegment from dictionary."""
        parsed_data = data.copy()
        
        if isinstance(parsed_data.get('timestamp'), str):
            parsed_data['timestamp'] = datetime.fromisoformat(parsed_data['timestamp'])
        
        if isinstance(parsed_data.get('created_at'), str):
            parsed_data['created_at'] = datetime.fromisoformat(parsed_data['created_at'])
        
        return cls(**parsed_data)


@dataclass
class ContextData:
    """
    Represents the current working memory of the AI.
    """
    chat_messages: List[ChatMessage]
    transcript_text: str  # Concatenated transcript
    transcript_segments: List[TranscriptSegment]
    total_chat_messages: int
    total_transcript_chars: int
    retrieved_at: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'chat_messages': [msg.to_dict() for msg in self.chat_messages],
            'transcript_text': self.transcript_text,
            'transcript_segments': [seg.to_dict() for seg in self.transcript_segments],
            'total_chat_messages': self.total_chat_messages,
            'total_transcript_chars': self.total_transcript_chars,
            'retrieved_at': self.retrieved_at.isoformat()
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ContextData':
        """Create ContextData from dictionary."""
        parsed_data = data.copy()
        
        parsed_data['chat_messages'] = [
            ChatMessage.from_dict(msg) for msg in data.get('chat_messages', [])
        ]
        
        parsed_data['transcript_segments'] = [
            TranscriptSegment.from_dict(seg) for seg in data.get('transcript_segments', [])
        ]
        
        if isinstance(parsed_data.get('retrieved_at'), str):
            parsed_data['retrieved_at'] = datetime.fromisoformat(parsed_data['retrieved_at'])
        
        return cls(**parsed_data)


@dataclass
class ContextConfig:
    """
    Configuration parameters for context window.
    """
    chat_message_limit: int  # 5-50
    transcript_char_limit: int  # 500-5000
    updated_at: datetime = field(default_factory=datetime.now)
    updated_by: str = 'system'  # 'system' or 'admin'
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'chat_message_limit': self.chat_message_limit,
            'transcript_char_limit': self.transcript_char_limit,
            'updated_at': self.updated_at.isoformat(),
            'updated_by': self.updated_by
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ContextConfig':
        """Create ContextConfig from dictionary."""
        parsed_data = data.copy()
        
        if isinstance(parsed_data.get('updated_at'), str):
            parsed_data['updated_at'] = datetime.fromisoformat(parsed_data['updated_at'])
        
        return cls(**parsed_data)
    
    def validate(self) -> tuple[bool, Optional[str]]:
        """
        Validate configuration values.
        
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not (5 <= self.chat_message_limit <= 50):
            return False, "chat_message_limit must be between 5 and 50"
        
        if not (500 <= self.transcript_char_limit <= 5000):
            return False, "transcript_char_limit must be between 500 and 5000"
        
        return True, None


@dataclass
class ContextSnapshot:
    """
    Immutable snapshot of context at a specific moment.
    """
    id: str  # UUID
    transaction_id: str  # Link to transaction that used this context
    chat_messages: List[ChatMessage]  # Frozen copy
    transcript_text: str  # Frozen copy
    transcript_segments: List[TranscriptSegment]  # Frozen copy
    created_at: datetime = field(default_factory=datetime.now)
    config_at_snapshot: Optional[ContextConfig] = None  # Configuration when snapshot was taken
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'id': self.id,
            'transaction_id': self.transaction_id,
            'chat_messages': [msg.to_dict() for msg in self.chat_messages],
            'transcript_text': self.transcript_text,
            'transcript_segments': [seg.to_dict() for seg in self.transcript_segments],
            'created_at': self.created_at.isoformat(),
            'config_at_snapshot': self.config_at_snapshot.to_dict() if self.config_at_snapshot else None
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ContextSnapshot':
        """Create ContextSnapshot from dictionary."""
        parsed_data = data.copy()
        
        parsed_data['chat_messages'] = [
            ChatMessage.from_dict(msg) for msg in data.get('chat_messages', [])
        ]
        
        parsed_data['transcript_segments'] = [
            TranscriptSegment.from_dict(seg) for seg in data.get('transcript_segments', [])
        ]
        
        if isinstance(parsed_data.get('created_at'), str):
            parsed_data['created_at'] = datetime.fromisoformat(parsed_data['created_at'])
        
        if data.get('config_at_snapshot'):
            parsed_data['config_at_snapshot'] = ContextConfig.from_dict(data['config_at_snapshot'])
        
        return cls(**parsed_data)


@dataclass
class ClearOperationLog:
    """
    Log entry for context clear operations.
    """
    id: str  # UUID
    operation_type: str  # 'chat' or 'transcript'
    timestamp: datetime
    cleared_by: str  # 'admin' or 'system'
    items_cleared: int = 0  # Number of items cleared
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'id': self.id,
            'operation_type': self.operation_type,
            'timestamp': self.timestamp.isoformat(),
            'cleared_by': self.cleared_by,
            'items_cleared': self.items_cleared
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ClearOperationLog':
        """Create ClearOperationLog from dictionary."""
        parsed_data = data.copy()
        
        if isinstance(parsed_data.get('timestamp'), str):
            parsed_data['timestamp'] = datetime.fromisoformat(parsed_data['timestamp'])
        
        return cls(**parsed_data)
