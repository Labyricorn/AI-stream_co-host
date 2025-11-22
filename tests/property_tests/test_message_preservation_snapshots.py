"""
Property-based tests for message preservation in snapshots.
Tests that messages in snapshots are preserved exactly as they were captured.
"""
import tempfile
import os
from datetime import datetime, timedelta
from hypothesis import given, strategies as st, settings
import uuid

from models.context import ChatMessage, TranscriptSegment, ContextSnapshot, ContextConfig
from repositories.context_repository import ContextRepository


@st.composite
def chat_message_strategy(draw):
    """
    Generate random ChatMessage objects for property testing.
    """
    message_id = str(uuid.uuid4())
    
    timestamp = draw(st.datetimes(
        min_value=datetime(2024, 1, 1),
        max_value=datetime(2025, 12, 31)
    ))
    
    created_at = draw(st.datetimes(
        min_value=timestamp,
        max_value=timestamp + timedelta(seconds=1)
    ))
    
    message = ChatMessage(
        id=message_id,
        username=draw(st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_categories=('Cs',)))),
        message=draw(st.text(min_size=1, max_size=500, alphabet=st.characters(blacklist_categories=('Cs',)))),
        timestamp=timestamp,
        platform=draw(st.sampled_from(['twitch', 'youtube', 'discord'])),
        metadata=draw(st.dictionaries(
            st.text(min_size=1, max_size=20, alphabet=st.characters(blacklist_categories=('Cs',))),
            st.one_of(
                st.text(max_size=100, alphabet=st.characters(blacklist_categories=('Cs',))),
                st.integers(),
                st.booleans()
            ),
            max_size=5
        )),
        created_at=created_at
    )
    
    return message


@st.composite
def transcript_segment_strategy(draw):
    """
    Generate random TranscriptSegment objects for property testing.
    """
    segment_id = str(uuid.uuid4())
    
    timestamp = draw(st.datetimes(
        min_value=datetime(2024, 1, 1),
        max_value=datetime(2025, 12, 31)
    ))
    
    created_at = draw(st.datetimes(
        min_value=timestamp,
        max_value=timestamp + timedelta(seconds=1)
    ))
    
    segment = TranscriptSegment(
        id=segment_id,
        text=draw(st.text(min_size=1, max_size=200, alphabet=st.characters(blacklist_categories=('Cs',)))),
        timestamp=timestamp,
        confidence=draw(st.floats(min_value=0.0, max_value=1.0)),
        speaker=draw(st.one_of(st.none(), st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_categories=('Cs',))))),
        created_at=created_at
    )
    
    return segment


@st.composite
def config_strategy(draw):
    """
    Generate random ContextConfig objects for property testing.
    """
    config = ContextConfig(
        chat_message_limit=draw(st.integers(min_value=5, max_value=50)),
        transcript_char_limit=draw(st.integers(min_value=500, max_value=5000)),
        updated_at=draw(st.datetimes(
            min_value=datetime(2024, 1, 1),
            max_value=datetime(2025, 12, 31)
        )),
        updated_by=draw(st.sampled_from(['system', 'admin']))
    )
    
    return config


# Feature: ai-short-term-memory, Property 4: Message preservation in snapshots
@given(
    messages=st.lists(chat_message_strategy(), min_size=1, max_size=20),
    transcript_segments=st.lists(transcript_segment_strategy(), min_size=0, max_size=10),
    config=config_strategy()
)
@settings(max_examples=100, deadline=1000)
def test_message_preservation_in_snapshots(messages, transcript_segments, config):
    """
    Property 4: Message preservation in snapshots
    
    For any chat message included in a context snapshot, retrieving the snapshot
    should return the exact same message text with no modifications.
    
    Validates: Requirements 1.5
    """
    # Create a temporary database for this test
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Create repository
        repo = ContextRepository(db_path)
        
        # Create transcript text from segments
        transcript_text = ' '.join(seg.text for seg in transcript_segments)
        
        # Create a snapshot
        transaction_id = str(uuid.uuid4())
        snapshot_id = str(uuid.uuid4())
        
        snapshot = ContextSnapshot(
            id=snapshot_id,
            transaction_id=transaction_id,
            chat_messages=messages,
            transcript_text=transcript_text,
            transcript_segments=transcript_segments,
            created_at=datetime.now(),
            config_at_snapshot=config
        )
        
        # Save the snapshot
        saved_id = repo.create_snapshot(snapshot)
        
        # Verify the snapshot ID was returned
        assert saved_id == snapshot_id, \
            f"Snapshot ID mismatch: expected {snapshot_id}, got {saved_id}"
        
        # Retrieve the snapshot
        retrieved_snapshot = repo.get_snapshot(snapshot_id)
        
        # Property 1: Snapshot should be retrieved successfully
        assert retrieved_snapshot is not None, \
            "Snapshot should be retrievable after creation"
        
        # Property 2: Number of messages should match
        assert len(retrieved_snapshot.chat_messages) == len(messages), \
            f"Message count mismatch: expected {len(messages)}, got {len(retrieved_snapshot.chat_messages)}"
        
        # Property 3: Each message should be preserved exactly
        for original_msg, retrieved_msg in zip(messages, retrieved_snapshot.chat_messages):
            # Message ID should match
            assert retrieved_msg.id == original_msg.id, \
                f"Message ID mismatch: expected {original_msg.id}, got {retrieved_msg.id}"
            
            # Username should match
            assert retrieved_msg.username == original_msg.username, \
                f"Username mismatch for message {original_msg.id}: expected {original_msg.username}, got {retrieved_msg.username}"
            
            # Message text should match exactly (no modifications)
            assert retrieved_msg.message == original_msg.message, \
                f"Message text mismatch for message {original_msg.id}: expected '{original_msg.message}', got '{retrieved_msg.message}'"
            
            # Timestamp should match
            assert retrieved_msg.timestamp.isoformat() == original_msg.timestamp.isoformat(), \
                f"Timestamp mismatch for message {original_msg.id}"
            
            # Platform should match
            assert retrieved_msg.platform == original_msg.platform, \
                f"Platform mismatch for message {original_msg.id}: expected {original_msg.platform}, got {retrieved_msg.platform}"
            
            # Metadata should match
            assert retrieved_msg.metadata == original_msg.metadata, \
                f"Metadata mismatch for message {original_msg.id}"
        
        # Property 4: Transcript text should be preserved exactly
        assert retrieved_snapshot.transcript_text == transcript_text, \
            f"Transcript text mismatch: expected '{transcript_text}', got '{retrieved_snapshot.transcript_text}'"
        
        # Property 5: Number of transcript segments should match
        assert len(retrieved_snapshot.transcript_segments) == len(transcript_segments), \
            f"Transcript segment count mismatch: expected {len(transcript_segments)}, got {len(retrieved_snapshot.transcript_segments)}"
        
        # Property 6: Each transcript segment should be preserved exactly
        for original_seg, retrieved_seg in zip(transcript_segments, retrieved_snapshot.transcript_segments):
            assert retrieved_seg.id == original_seg.id, \
                f"Segment ID mismatch: expected {original_seg.id}, got {retrieved_seg.id}"
            
            assert retrieved_seg.text == original_seg.text, \
                f"Segment text mismatch for segment {original_seg.id}: expected '{original_seg.text}', got '{retrieved_seg.text}'"
            
            assert retrieved_seg.timestamp.isoformat() == original_seg.timestamp.isoformat(), \
                f"Segment timestamp mismatch for segment {original_seg.id}"
        
        # Property 7: Configuration should be preserved
        if config:
            assert retrieved_snapshot.config_at_snapshot is not None, \
                "Configuration should be preserved in snapshot"
            
            assert retrieved_snapshot.config_at_snapshot.chat_message_limit == config.chat_message_limit, \
                f"Config chat_message_limit mismatch: expected {config.chat_message_limit}, got {retrieved_snapshot.config_at_snapshot.chat_message_limit}"
            
            assert retrieved_snapshot.config_at_snapshot.transcript_char_limit == config.transcript_char_limit, \
                f"Config transcript_char_limit mismatch: expected {config.transcript_char_limit}, got {retrieved_snapshot.config_at_snapshot.transcript_char_limit}"
        
        # Property 8: Transaction ID should be preserved
        assert retrieved_snapshot.transaction_id == transaction_id, \
            f"Transaction ID mismatch: expected {transaction_id}, got {retrieved_snapshot.transaction_id}"
        
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)


# Feature: ai-short-term-memory, Property 4: Message preservation in snapshots (special characters)
@given(
    special_text=st.text(min_size=1, max_size=100, alphabet=st.characters(
        whitelist_categories=('Lu', 'Ll', 'Nd', 'Po', 'Zs'),
        blacklist_categories=('Cs',)
    ))
)
@settings(max_examples=100, deadline=1000)
def test_message_preservation_special_characters(special_text):
    """
    Property 4: Message preservation in snapshots (special characters)
    
    Messages with special characters, punctuation, and unicode should be
    preserved exactly in snapshots.
    
    Validates: Requirements 1.5
    """
    # Create a temporary database for this test
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Create repository
        repo = ContextRepository(db_path)
        
        # Create a message with special text
        message = ChatMessage(
            id=str(uuid.uuid4()),
            username="test_user",
            message=special_text,
            timestamp=datetime.now(),
            platform='twitch',
            metadata={},
            created_at=datetime.now()
        )
        
        # Create a snapshot with this message
        snapshot = ContextSnapshot(
            id=str(uuid.uuid4()),
            transaction_id=str(uuid.uuid4()),
            chat_messages=[message],
            transcript_text="",
            transcript_segments=[],
            created_at=datetime.now(),
            config_at_snapshot=None
        )
        
        # Save and retrieve
        repo.create_snapshot(snapshot)
        retrieved_snapshot = repo.get_snapshot(snapshot.id)
        
        # Property: Special characters should be preserved exactly
        assert len(retrieved_snapshot.chat_messages) == 1, \
            "Should have exactly one message"
        
        retrieved_message = retrieved_snapshot.chat_messages[0]
        assert retrieved_message.message == special_text, \
            f"Special characters not preserved: expected '{special_text}', got '{retrieved_message.message}'"
        
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)


# Feature: ai-short-term-memory, Property 4: Message preservation in snapshots (empty snapshot)
def test_message_preservation_empty_snapshot():
    """
    Property 4: Message preservation in snapshots (empty snapshot)
    
    Snapshots with no messages or transcript should be preserved correctly.
    
    Validates: Requirements 1.5
    """
    # Create a temporary database for this test
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Create repository
        repo = ContextRepository(db_path)
        
        # Create an empty snapshot
        snapshot = ContextSnapshot(
            id=str(uuid.uuid4()),
            transaction_id=str(uuid.uuid4()),
            chat_messages=[],
            transcript_text="",
            transcript_segments=[],
            created_at=datetime.now(),
            config_at_snapshot=None
        )
        
        # Save and retrieve
        repo.create_snapshot(snapshot)
        retrieved_snapshot = repo.get_snapshot(snapshot.id)
        
        # Property: Empty snapshot should be preserved
        assert retrieved_snapshot is not None, \
            "Empty snapshot should be retrievable"
        
        assert len(retrieved_snapshot.chat_messages) == 0, \
            "Empty snapshot should have no messages"
        
        assert retrieved_snapshot.transcript_text == "", \
            "Empty snapshot should have empty transcript"
        
        assert len(retrieved_snapshot.transcript_segments) == 0, \
            "Empty snapshot should have no transcript segments"
        
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)


# Feature: ai-short-term-memory, Property 4: Message preservation in snapshots (nonexistent snapshot)
def test_message_preservation_nonexistent_snapshot():
    """
    Property 4: Message preservation in snapshots (nonexistent snapshot)
    
    Attempting to retrieve a nonexistent snapshot should return None.
    
    Validates: Requirements 1.5
    """
    # Create a temporary database for this test
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Create repository
        repo = ContextRepository(db_path)
        
        # Try to retrieve a nonexistent snapshot
        nonexistent_id = str(uuid.uuid4())
        retrieved_snapshot = repo.get_snapshot(nonexistent_id)
        
        # Property: Should return None for nonexistent snapshot
        assert retrieved_snapshot is None, \
            f"Should return None for nonexistent snapshot, got {retrieved_snapshot}"
        
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)
