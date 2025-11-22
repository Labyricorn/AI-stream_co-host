"""
Unit tests for Context Management Service.
Tests basic functionality and integration with repository.
"""
import pytest
import tempfile
import os
from datetime import datetime, timedelta
import uuid

from models.context import ChatMessage, TranscriptSegment, ContextConfig
from repositories.context_repository import ContextRepository
from services.context_service import ContextService


@pytest.fixture
def temp_db():
    """Create a temporary database for testing."""
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    yield db_path
    
    # Cleanup
    if os.path.exists(db_path):
        os.unlink(db_path)


@pytest.fixture
def context_service(temp_db):
    """Create a ContextService instance with temporary database."""
    repository = ContextRepository(temp_db)
    service = ContextService(repository, socket_server=None)
    return service


def test_add_chat_message(context_service):
    """Test adding a chat message to the buffer."""
    msg = ChatMessage(
        id=str(uuid.uuid4()),
        username="testuser",
        message="Test message",
        timestamp=datetime.now(),
        platform='twitch',
        metadata={},
        created_at=datetime.now()
    )
    
    context_service.add_chat_message(msg)
    
    context = context_service.get_current_context()
    assert len(context.chat_messages) == 1
    assert context.chat_messages[0].username == "testuser"
    assert context.chat_messages[0].message == "Test message"


def test_add_transcript_segment(context_service):
    """Test adding a transcript segment to the buffer."""
    segment = TranscriptSegment(
        id=str(uuid.uuid4()),
        text="Test transcript",
        timestamp=datetime.now(),
        confidence=0.95,
        speaker='streamer',
        created_at=datetime.now()
    )
    
    context_service.add_transcript_segment(segment)
    
    context = context_service.get_current_context()
    assert len(context.transcript_text) > 0
    assert "Test transcript" in context.transcript_text


def test_create_and_retrieve_snapshot(context_service):
    """Test creating and retrieving a context snapshot."""
    # Add some data
    msg = ChatMessage(
        id=str(uuid.uuid4()),
        username="testuser",
        message="Test message",
        timestamp=datetime.now(),
        platform='twitch',
        metadata={},
        created_at=datetime.now()
    )
    context_service.add_chat_message(msg)
    
    # Create snapshot
    transaction_id = str(uuid.uuid4())
    snapshot_id = context_service.create_snapshot(transaction_id)
    
    # Retrieve snapshot
    snapshot = context_service.get_snapshot(snapshot_id)
    
    assert snapshot is not None
    assert snapshot.transaction_id == transaction_id
    assert len(snapshot.chat_messages) == 1
    assert snapshot.chat_messages[0].username == "testuser"


def test_clear_chat_context(context_service):
    """Test clearing chat context."""
    # Add messages
    for i in range(5):
        msg = ChatMessage(
            id=str(uuid.uuid4()),
            username=f"user{i}",
            message=f"Message {i}",
            timestamp=datetime.now() + timedelta(seconds=i),
            platform='twitch',
            metadata={},
            created_at=datetime.now() + timedelta(seconds=i)
        )
        context_service.add_chat_message(msg)
    
    # Verify messages exist
    context_before = context_service.get_current_context()
    assert len(context_before.chat_messages) == 5
    
    # Clear
    context_service.clear_chat_context()
    
    # Verify cleared
    context_after = context_service.get_current_context()
    assert len(context_after.chat_messages) == 0


def test_clear_transcript_context(context_service):
    """Test clearing transcript context."""
    # Add segments
    for i in range(5):
        segment = TranscriptSegment(
            id=str(uuid.uuid4()),
            text=f"Segment {i}. ",
            timestamp=datetime.now() + timedelta(seconds=i),
            confidence=0.95,
            speaker='streamer',
            created_at=datetime.now() + timedelta(seconds=i)
        )
        context_service.add_transcript_segment(segment)
    
    # Verify segments exist
    context_before = context_service.get_current_context()
    assert len(context_before.transcript_text) > 0
    
    # Clear
    context_service.clear_transcript_context()
    
    # Verify cleared
    context_after = context_service.get_current_context()
    assert len(context_after.transcript_text) == 0


def test_update_and_get_config(context_service):
    """Test updating and retrieving configuration."""
    # Update config
    new_config = ContextConfig(
        chat_message_limit=25,
        transcript_char_limit=3000,
        updated_by='test'
    )
    context_service.update_config(new_config)
    
    # Retrieve config
    retrieved_config = context_service.get_config()
    
    assert retrieved_config.chat_message_limit == 25
    assert retrieved_config.transcript_char_limit == 3000


def test_config_validation(context_service):
    """Test that invalid configuration is rejected."""
    # Try to set invalid chat limit (too low)
    invalid_config = ContextConfig(
        chat_message_limit=2,  # Below minimum of 5
        transcript_char_limit=2000,
        updated_by='test'
    )
    
    with pytest.raises(ValueError):
        context_service.update_config(invalid_config)
    
    # Try to set invalid transcript limit (too high)
    invalid_config2 = ContextConfig(
        chat_message_limit=15,
        transcript_char_limit=10000,  # Above maximum of 5000
        updated_by='test'
    )
    
    with pytest.raises(ValueError):
        context_service.update_config(invalid_config2)


def test_fifo_buffer_behavior(context_service):
    """Test that chat buffer follows FIFO behavior."""
    # Set small limit (minimum is 5)
    config = ContextConfig(
        chat_message_limit=5,
        transcript_char_limit=2000,
        updated_by='test'
    )
    context_service.update_config(config)
    
    # Add more messages than limit
    message_ids = []
    for i in range(10):
        msg = ChatMessage(
            id=str(uuid.uuid4()),
            username=f"user{i}",
            message=f"Message {i}",
            timestamp=datetime.now() + timedelta(seconds=i),
            platform='twitch',
            metadata={},
            created_at=datetime.now() + timedelta(seconds=i)
        )
        context_service.add_chat_message(msg)
        message_ids.append(msg.id)
    
    # Get context
    context = context_service.get_current_context()
    
    # Should only have 5 messages (the most recent ones)
    assert len(context.chat_messages) == 5
    
    # Should be the last 5 messages
    context_ids = [msg.id for msg in context.chat_messages]
    assert context_ids == message_ids[-5:]
