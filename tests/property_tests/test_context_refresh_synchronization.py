"""
Property-Based Test: Context Refresh Synchronization

**Feature: ai-short-term-memory, Property 16: Context refresh synchronization**
**Validates: Requirements 5.3**

Property: For any backend context state, executing a refresh operation should result 
in the UI displaying data that matches the backend state.

This property ensures that the refresh functionality correctly synchronizes the 
frontend display with the backend database state, providing users with accurate 
and up-to-date context information.
"""
import pytest
import tempfile
import os
from hypothesis import given, strategies as st, settings, assume
from datetime import datetime, timedelta
import uuid
import json

from models.context import ChatMessage, TranscriptSegment, ContextConfig
from repositories.context_repository import ContextRepository
from services.context_service import ContextService


# Strategies for generating test data

@st.composite
def chat_message_strategy(draw):
    """Generate a random ChatMessage."""
    return ChatMessage(
        id=str(uuid.uuid4()),
        username=draw(st.text(min_size=1, max_size=20, alphabet=st.characters(
            whitelist_categories=('Lu', 'Ll', 'Nd'), min_codepoint=65, max_codepoint=122
        ))),
        message=draw(st.text(min_size=1, max_size=200)),
        timestamp=datetime.now() - timedelta(seconds=draw(st.integers(min_value=0, max_value=3600))),
        platform=draw(st.sampled_from(['twitch', 'youtube', 'discord'])),
        metadata={},
        created_at=datetime.now()
    )


@st.composite
def transcript_segment_strategy(draw):
    """Generate a random TranscriptSegment."""
    return TranscriptSegment(
        id=str(uuid.uuid4()),
        text=draw(st.text(min_size=1, max_size=100)),
        timestamp=datetime.now() - timedelta(seconds=draw(st.integers(min_value=0, max_value=3600))),
        confidence=draw(st.floats(min_value=0.0, max_value=1.0)),
        speaker=draw(st.one_of(st.none(), st.just('streamer'))),
        created_at=datetime.now()
    )


@st.composite
def context_state_strategy(draw):
    """Generate a random context state with messages and transcript segments."""
    num_messages = draw(st.integers(min_value=0, max_value=50))
    num_segments = draw(st.integers(min_value=0, max_value=20))
    
    messages = [draw(chat_message_strategy()) for _ in range(num_messages)]
    segments = [draw(transcript_segment_strategy()) for _ in range(num_segments)]
    
    return {
        'messages': messages,
        'segments': segments
    }


class TestContextRefreshSynchronization:
    """
    Property-based tests for context refresh synchronization.
    
    These tests verify that refreshing context from the backend always returns
    data that matches the current backend state.
    """
    
    def _create_service(self):
        """Helper to create a fresh context service with temporary database."""
        # Create temporary database file
        tmp_file = tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.db')
        db_path = tmp_file.name
        tmp_file.close()
        
        repository = ContextRepository(db_path)
        service = ContextService(repository, socket_server=None)
        return service, db_path
    
    @given(context_state=context_state_strategy())
    @settings(max_examples=100, deadline=None)
    def test_refresh_returns_current_backend_state(self, context_state):
        """
        Property: For any backend context state, refreshing should return that exact state.
        
        This test:
        1. Populates the backend with a random set of messages and transcript segments
        2. Calls get_current_context() (simulating a refresh)
        3. Verifies that the returned data matches what was stored in the backend
        """
        service, db_path = self._create_service()
        
        try:
            messages = context_state['messages']
            segments = context_state['segments']
            
            # Populate backend with test data
            for message in messages:
                service.add_chat_message(message)
            
            for segment in segments:
                service.add_transcript_segment(segment)
            
            # Get current configuration to know the limits
            config = service.get_config()
            
            # Simulate refresh by getting current context
            refreshed_context = service.get_current_context()
            
            # Verify that refreshed context matches backend state (within configured limits)
            expected_message_count = min(len(messages), config.chat_message_limit)
            assert len(refreshed_context.chat_messages) == expected_message_count, \
                f"Expected {expected_message_count} messages, got {len(refreshed_context.chat_messages)}"
            
            # Verify messages are the most recent ones (FIFO buffer)
            if messages:
                # Sort messages by created_at to get the most recent
                sorted_messages = sorted(messages, key=lambda m: m.created_at, reverse=True)
                expected_messages = sorted_messages[:config.chat_message_limit]
                
                # Get IDs of refreshed messages
                refreshed_ids = {msg.id for msg in refreshed_context.chat_messages}
                expected_ids = {msg.id for msg in expected_messages}
                
                assert refreshed_ids == expected_ids, \
                    "Refreshed messages don't match expected most recent messages"
            
            # Verify transcript is within character limit
            assert len(refreshed_context.transcript_text) <= config.transcript_char_limit, \
                f"Transcript exceeds limit: {len(refreshed_context.transcript_text)} > {config.transcript_char_limit}"
            
            # Verify transcript segments are present if we added any
            if segments:
                assert len(refreshed_context.transcript_segments) > 0, \
                    "Expected transcript segments but got none"
        finally:
            # Cleanup
            if os.path.exists(db_path):
                os.unlink(db_path)
    
    @given(
        initial_state=context_state_strategy(),
        updated_state=context_state_strategy()
    )
    @settings(max_examples=100, deadline=None)
    def test_refresh_reflects_state_changes(self, initial_state, updated_state):
        """
        Property: For any two different backend states, refreshing after a state change
        should return the new state, not the old state.
        
        This test:
        1. Populates backend with initial state
        2. Gets context (first refresh)
        3. Clears and populates with new state
        4. Gets context again (second refresh)
        5. Verifies second refresh returns new state, not old state
        """
        service, db_path = self._create_service()
        
        try:
            
            # Populate with initial state
            for message in initial_state['messages']:
                service.add_chat_message(message)
            
            for segment in initial_state['segments']:
                service.add_transcript_segment(segment)
            
            # First refresh
            first_context = service.get_current_context()
            first_message_ids = {msg.id for msg in first_context.chat_messages}
            
            # Clear context
            service.clear_chat_context()
            service.clear_transcript_context()
            
            # Populate with updated state
            for message in updated_state['messages']:
                service.add_chat_message(message)
            
            for segment in updated_state['segments']:
                service.add_transcript_segment(segment)
            
            # Second refresh
            second_context = service.get_current_context()
            second_message_ids = {msg.id for msg in second_context.chat_messages}
            
            # Verify that second refresh doesn't contain old messages
            overlap = first_message_ids & second_message_ids
            assert len(overlap) == 0, \
                f"Refresh returned old messages after state change: {overlap}"
        
            # Verify second refresh contains new messages (within limits)
            config = service.get_config()
            expected_count = min(len(updated_state['messages']), config.chat_message_limit)
            assert len(second_context.chat_messages) == expected_count, \
                f"Expected {expected_count} messages after refresh, got {len(second_context.chat_messages)}"
        finally:
            # Cleanup
            if os.path.exists(db_path):
                os.unlink(db_path)
    
    @given(
        messages=st.lists(chat_message_strategy(), min_size=1, max_size=30),
        config_limit=st.integers(min_value=5, max_value=50)
    )
    @settings(max_examples=100, deadline=None)
    def test_refresh_respects_configuration_limits(self, messages, config_limit):
        """
        Property: For any backend state and configuration limit, refreshing should
        return at most the configured number of messages.
        
        This test:
        1. Sets a specific configuration limit
        2. Populates backend with messages
        3. Refreshes context
        4. Verifies returned messages don't exceed the limit
        """
        service, db_path = self._create_service()
        
        try:
            # Update configuration
            new_config = ContextConfig(
                chat_message_limit=config_limit,
                transcript_char_limit=2000,
                updated_at=datetime.now(),
                updated_by='test'
            )
            service.update_config(new_config)
            
            # Populate backend
            for message in messages:
                service.add_chat_message(message)
            
            # Refresh context
            refreshed_context = service.get_current_context()
            
            # Verify limit is respected
            assert len(refreshed_context.chat_messages) <= config_limit, \
                f"Refresh returned {len(refreshed_context.chat_messages)} messages, exceeds limit of {config_limit}"
            
            # Verify we get exactly the limit if we have enough messages
            if len(messages) >= config_limit:
                assert len(refreshed_context.chat_messages) == config_limit, \
                    f"Expected exactly {config_limit} messages when enough are available"
        finally:
            # Cleanup
            if os.path.exists(db_path):
                os.unlink(db_path)
    
    @given(context_state=context_state_strategy())
    @settings(max_examples=100, deadline=None)
    def test_multiple_refreshes_return_consistent_state(self, context_state):
        """
        Property: For any backend state, multiple consecutive refreshes without
        state changes should return identical data.
        
        This test:
        1. Populates backend with test data
        2. Performs multiple refreshes
        3. Verifies all refreshes return the same data
        """
        service, db_path = self._create_service()
        
        try:
            messages = context_state['messages']
            segments = context_state['segments']
            
            # Populate backend
            for message in messages:
                service.add_chat_message(message)
            
            for segment in segments:
                service.add_transcript_segment(segment)
            
            # Perform multiple refreshes
            refresh_results = []
            for _ in range(3):
                context = service.get_current_context()
                refresh_results.append({
                    'message_ids': {msg.id for msg in context.chat_messages},
                    'message_count': len(context.chat_messages),
                    'transcript_length': len(context.transcript_text),
                    'segment_count': len(context.transcript_segments)
                })
            
            # Verify all refreshes return the same data
            first_result = refresh_results[0]
            for i, result in enumerate(refresh_results[1:], start=2):
                assert result['message_ids'] == first_result['message_ids'], \
                    f"Refresh {i} returned different messages than first refresh"
                assert result['message_count'] == first_result['message_count'], \
                    f"Refresh {i} returned different message count than first refresh"
                assert result['transcript_length'] == first_result['transcript_length'], \
                    f"Refresh {i} returned different transcript length than first refresh"
                assert result['segment_count'] == first_result['segment_count'], \
                    f"Refresh {i} returned different segment count than first refresh"
        finally:
            # Cleanup
            if os.path.exists(db_path):
                os.unlink(db_path)
    
    @given(
        messages=st.lists(chat_message_strategy(), min_size=5, max_size=20),
        segments=st.lists(transcript_segment_strategy(), min_size=3, max_size=10)
    )
    @settings(max_examples=100, deadline=None)
    def test_refresh_includes_all_required_fields(self, messages, segments):
        """
        Property: For any backend state, refreshed context should include all
        required fields with correct types and values.
        
        This test:
        1. Populates backend with test data
        2. Refreshes context
        3. Verifies all required fields are present and valid
        """
        service, db_path = self._create_service()
        
        try:
            # Populate backend
            for message in messages:
                service.add_chat_message(message)
            
            for segment in segments:
                service.add_transcript_segment(segment)
            
            # Refresh context
            context = service.get_current_context()
            
            # Verify required fields exist
            assert hasattr(context, 'chat_messages'), "Missing chat_messages field"
            assert hasattr(context, 'transcript_text'), "Missing transcript_text field"
            assert hasattr(context, 'transcript_segments'), "Missing transcript_segments field"
            assert hasattr(context, 'total_chat_messages'), "Missing total_chat_messages field"
            assert hasattr(context, 'total_transcript_chars'), "Missing total_transcript_chars field"
            assert hasattr(context, 'retrieved_at'), "Missing retrieved_at field"
            
            # Verify field types
            assert isinstance(context.chat_messages, list), "chat_messages should be a list"
            assert isinstance(context.transcript_text, str), "transcript_text should be a string"
            assert isinstance(context.transcript_segments, list), "transcript_segments should be a list"
            assert isinstance(context.total_chat_messages, int), "total_chat_messages should be an int"
            assert isinstance(context.total_transcript_chars, int), "total_transcript_chars should be an int"
            assert isinstance(context.retrieved_at, datetime), "retrieved_at should be a datetime"
            
            # Verify counts match actual data
            assert context.total_chat_messages == len(context.chat_messages), \
                "total_chat_messages doesn't match actual count"
            assert context.total_transcript_chars == len(context.transcript_text), \
                "total_transcript_chars doesn't match actual length"
            
            # Verify each message has required fields
            for msg in context.chat_messages:
                assert hasattr(msg, 'id'), "Message missing id field"
                assert hasattr(msg, 'username'), "Message missing username field"
                assert hasattr(msg, 'message'), "Message missing message field"
                assert hasattr(msg, 'timestamp'), "Message missing timestamp field"
                assert hasattr(msg, 'platform'), "Message missing platform field"
            
            # Verify each segment has required fields
            for seg in context.transcript_segments:
                assert hasattr(seg, 'id'), "Segment missing id field"
                assert hasattr(seg, 'text'), "Segment missing text field"
                assert hasattr(seg, 'timestamp'), "Segment missing timestamp field"
        finally:
            # Cleanup
            if os.path.exists(db_path):
                os.unlink(db_path)
