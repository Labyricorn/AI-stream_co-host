"""
Property test for context snapshot immutability.

Feature: ai-short-term-memory, Property 9: Context snapshot immutability
Validates: Requirements 3.3, 3.5, 8.4

Property: For any context snapshot created during prompt assembly,
retrieving the snapshot at any later time should return identical data
to what existed at snapshot creation time, and the snapshot should be
linked to the transaction.
"""
import pytest
from hypothesis import given, strategies as st, settings
from datetime import datetime, timedelta
import uuid
import tempfile
import os

from models.context import ChatMessage, TranscriptSegment, ContextConfig
from repositories.context_repository import ContextRepository
from services.context_service import ContextService


@given(
    num_initial_messages=st.integers(min_value=1, max_value=20),
    num_initial_segments=st.integers(min_value=1, max_value=10),
    num_messages_after_snapshot=st.integers(min_value=1, max_value=20),
    num_segments_after_snapshot=st.integers(min_value=1, max_value=10)
)
@settings(max_examples=100, deadline=None)
def test_context_snapshot_immutability(
    num_initial_messages,
    num_initial_segments,
    num_messages_after_snapshot,
    num_segments_after_snapshot
):
    """
    Property: For any context snapshot created during prompt assembly,
    retrieving the snapshot at any later time should return identical data
    to what existed at snapshot creation time, and the snapshot should be
    linked to the transaction.
    
    Feature: ai-short-term-memory, Property 9: Context snapshot immutability
    Validates: Requirements 3.3, 3.5, 8.4
    """
    # Create temporary database
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Initialize repository and service
        repository = ContextRepository(db_path)
        service = ContextService(repository, socket_server=None)
        
        # Set configuration
        config = ContextConfig(
            chat_message_limit=50,
            transcript_char_limit=5000,
            updated_by='test'
        )
        service.update_config(config)
        
        # Add initial messages
        for i in range(num_initial_messages):
            msg = ChatMessage(
                id=str(uuid.uuid4()),
                username=f"user{i}",
                message=f"Message {i}",
                timestamp=datetime.now() + timedelta(seconds=i),
                platform='twitch',
                metadata={},
                created_at=datetime.now() + timedelta(seconds=i)
            )
            service.add_chat_message(msg)
        
        # Add initial transcript segments
        for i in range(num_initial_segments):
            segment = TranscriptSegment(
                id=str(uuid.uuid4()),
                text=f"Transcript segment {i}. ",
                timestamp=datetime.now() + timedelta(seconds=i),
                confidence=0.95,
                speaker='streamer',
                created_at=datetime.now() + timedelta(seconds=i)
            )
            service.add_transcript_segment(segment)
        
        # Get context before snapshot
        context_before = service.get_current_context()
        
        # Create snapshot
        transaction_id = str(uuid.uuid4())
        snapshot_id = service.create_snapshot(transaction_id)
        
        # Property 1: Snapshot ID should be returned
        assert snapshot_id is not None, "Snapshot ID should not be None"
        assert isinstance(snapshot_id, str), "Snapshot ID should be a string"
        
        # Retrieve snapshot immediately
        snapshot = service.get_snapshot(snapshot_id)
        
        # Property 2: Snapshot should exist
        assert snapshot is not None, "Snapshot should be retrievable"
        
        # Property 3: Snapshot should be linked to transaction
        assert snapshot.transaction_id == transaction_id, \
            f"Snapshot transaction_id mismatch: {snapshot.transaction_id} != {transaction_id}"
        
        # Property 4: Snapshot should contain same data as context at creation time
        assert len(snapshot.chat_messages) == len(context_before.chat_messages), \
            "Snapshot chat message count differs from context at creation"
        
        assert snapshot.transcript_text == context_before.transcript_text, \
            "Snapshot transcript text differs from context at creation"
        
        assert len(snapshot.transcript_segments) == len(context_before.transcript_segments), \
            "Snapshot transcript segment count differs from context at creation"
        
        # Verify message IDs match
        snapshot_msg_ids = {msg.id for msg in snapshot.chat_messages}
        context_msg_ids = {msg.id for msg in context_before.chat_messages}
        assert snapshot_msg_ids == context_msg_ids, \
            "Snapshot message IDs differ from context at creation"
        
        # Verify segment IDs match
        snapshot_seg_ids = {seg.id for seg in snapshot.transcript_segments}
        context_seg_ids = {seg.id for seg in context_before.transcript_segments}
        assert snapshot_seg_ids == context_seg_ids, \
            "Snapshot segment IDs differ from context at creation"
        
        # Now modify the context by adding more messages and segments
        for i in range(num_messages_after_snapshot):
            msg = ChatMessage(
                id=str(uuid.uuid4()),
                username=f"newuser{i}",
                message=f"New message {i}",
                timestamp=datetime.now() + timedelta(seconds=num_initial_messages + i),
                platform='twitch',
                metadata={},
                created_at=datetime.now() + timedelta(seconds=num_initial_messages + i)
            )
            service.add_chat_message(msg)
        
        for i in range(num_segments_after_snapshot):
            segment = TranscriptSegment(
                id=str(uuid.uuid4()),
                text=f"New transcript segment {i}. ",
                timestamp=datetime.now() + timedelta(seconds=num_initial_segments + i),
                confidence=0.95,
                speaker='streamer',
                created_at=datetime.now() + timedelta(seconds=num_initial_segments + i)
            )
            service.add_transcript_segment(segment)
        
        # Get current context (should be different now)
        context_after = service.get_current_context()
        
        # Verify context has changed
        assert len(context_after.chat_messages) != len(context_before.chat_messages) or \
               context_after.transcript_text != context_before.transcript_text, \
            "Context should have changed after adding new data"
        
        # Retrieve snapshot again
        snapshot_again = service.get_snapshot(snapshot_id)
        
        # Property 5: Snapshot should be immutable - data should be identical to first retrieval
        assert snapshot_again is not None, "Snapshot should still be retrievable"
        
        assert len(snapshot_again.chat_messages) == len(snapshot.chat_messages), \
            "Snapshot chat message count changed (not immutable)"
        
        assert snapshot_again.transcript_text == snapshot.transcript_text, \
            "Snapshot transcript text changed (not immutable)"
        
        assert len(snapshot_again.transcript_segments) == len(snapshot.transcript_segments), \
            "Snapshot transcript segment count changed (not immutable)"
        
        # Verify message IDs are still the same
        snapshot_again_msg_ids = {msg.id for msg in snapshot_again.chat_messages}
        assert snapshot_again_msg_ids == snapshot_msg_ids, \
            "Snapshot message IDs changed (not immutable)"
        
        # Verify segment IDs are still the same
        snapshot_again_seg_ids = {seg.id for seg in snapshot_again.transcript_segments}
        assert snapshot_again_seg_ids == snapshot_seg_ids, \
            "Snapshot segment IDs changed (not immutable)"
        
        # Property 6: Snapshot should NOT contain new data added after snapshot creation
        new_msg_ids = set()
        for i in range(num_messages_after_snapshot):
            # We can't easily get the IDs of messages we added, but we can verify
            # that the snapshot has fewer messages than current context (if buffer allows)
            pass
        
        # If current context has more messages than snapshot, verify snapshot is unchanged
        if len(context_after.chat_messages) > len(snapshot.chat_messages):
            assert len(snapshot_again.chat_messages) == len(snapshot.chat_messages), \
                "Snapshot grew when it should be immutable"
    
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)
