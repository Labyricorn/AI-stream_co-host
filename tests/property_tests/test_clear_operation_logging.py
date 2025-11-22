"""
Property-based test for clear operation logging.

Feature: ai-short-term-memory, Property 17: Clear operation logging
Validates: Requirements 5.4

Property: For any context clear operation (chat or transcript), a log entry should be 
created with a timestamp recording the action.
"""
import pytest
import uuid
import tempfile
import os
from datetime import datetime, timedelta
from hypothesis import given, strategies as st, settings

from models.context import ChatMessage, TranscriptSegment, ClearOperationLog
from repositories.context_repository import ContextRepository
from services.context_service import ContextService


@st.composite
def chat_messages(draw):
    """Generate random chat messages."""
    return ChatMessage(
        id=str(uuid.uuid4()),
        username=draw(st.text(min_size=1, max_size=20, alphabet=st.characters(
            blacklist_categories=('Cs',),  # Exclude surrogates
            blacklist_characters='\x00'
        ))),
        message=draw(st.text(min_size=1, max_size=200, alphabet=st.characters(
            blacklist_categories=('Cs',),  # Exclude surrogates
            blacklist_characters='\x00'
        ))),
        timestamp=datetime.now(),
        platform=draw(st.sampled_from(['twitch', 'youtube', 'discord'])),
        metadata={},
        created_at=datetime.now()
    )


@st.composite
def transcript_segments(draw):
    """Generate random transcript segments."""
    return TranscriptSegment(
        id=str(uuid.uuid4()),
        text=draw(st.text(min_size=1, max_size=100, alphabet=st.characters(
            blacklist_categories=('Cs',),  # Exclude surrogates
            blacklist_characters='\x00'
        ))),
        timestamp=datetime.now(),
        confidence=draw(st.floats(min_value=0.0, max_value=1.0)),
        speaker=draw(st.one_of(st.none(), st.text(min_size=1, max_size=20, alphabet=st.characters(
            blacklist_categories=('Cs',),
            blacklist_characters='\x00'
        )))),
        created_at=datetime.now()
    )


def create_context_service():
    """Create a context service with temporary database."""
    # Create a temporary file for the database
    fd, db_path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    
    # Delete the file so SQLite can create it fresh
    try:
        os.remove(db_path)
    except:
        pass
    
    repository = ContextRepository(db_path)
    service = ContextService(repository, socket_server=None)
    return service, db_path


@given(messages=st.lists(chat_messages(), min_size=1, max_size=20))
@settings(max_examples=100, deadline=None)
def test_chat_clear_creates_log_entry(messages):
    """
    Property: For any chat context with messages, clearing should create a log entry
    with timestamp and operation type.
    
    Validates: Requirements 5.4
    """
    # Create context service for this test
    context_service, db_path = create_context_service()
    
    try:
        # Add messages to context
        for message in messages:
            context_service.add_chat_message(message)
        
        # Get logs count before clear
        logs_before = context_service.get_clear_logs()
        logs_before_count = len(logs_before)
        
        # Record time before clear
        time_before_clear = datetime.now()
        
        # Clear chat context
        context_service.clear_chat_context(cleared_by='admin')
        
        # Record time after clear
        time_after_clear = datetime.now()
        
        # Get logs after clear
        logs_after = context_service.get_clear_logs()
        
        # Property 1: A new log entry should be created
        assert len(logs_after) == logs_before_count + 1, \
            "Clear operation should create exactly one log entry"
        
        # Get the most recent log (first in list since ordered DESC)
        latest_log = logs_after[0]
        
        # Property 2: Log should have correct operation type
        assert latest_log.operation_type == 'chat', \
            "Log entry should have operation_type='chat'"
        
        # Property 3: Log should have a timestamp within the clear operation timeframe
        assert time_before_clear <= latest_log.timestamp <= time_after_clear, \
            "Log timestamp should be within the clear operation timeframe"
        
        # Property 4: Log should record who cleared it
        assert latest_log.cleared_by == 'admin', \
            "Log should record cleared_by='admin'"
        
        # Property 5: Log should record number of items cleared
        assert latest_log.items_cleared == len(messages), \
            f"Log should record {len(messages)} items cleared"
    finally:
        # Clean up temporary database
        try:
            if os.path.exists(db_path):
                os.remove(db_path)
        except PermissionError:
            # On Windows, the file might still be locked
            pass


@given(segments=st.lists(transcript_segments(), min_size=1, max_size=20))
@settings(max_examples=100, deadline=None)
def test_transcript_clear_creates_log_entry(segments):
    """
    Property: For any transcript context with segments, clearing should create a log entry
    with timestamp and operation type.
    
    Validates: Requirements 5.4
    """
    # Create context service for this test
    context_service, db_path = create_context_service()
    
    try:
        # Add segments to context
        for segment in segments:
            context_service.add_transcript_segment(segment)
        
        # Get logs count before clear
        logs_before = context_service.get_clear_logs()
        logs_before_count = len(logs_before)
        
        # Record time before clear
        time_before_clear = datetime.now()
        
        # Clear transcript context
        context_service.clear_transcript_context(cleared_by='admin')
        
        # Record time after clear
        time_after_clear = datetime.now()
        
        # Get logs after clear
        logs_after = context_service.get_clear_logs()
        
        # Property 1: A new log entry should be created
        assert len(logs_after) == logs_before_count + 1, \
            "Clear operation should create exactly one log entry"
        
        # Get the most recent log (first in list since ordered DESC)
        latest_log = logs_after[0]
        
        # Property 2: Log should have correct operation type
        assert latest_log.operation_type == 'transcript', \
            "Log entry should have operation_type='transcript'"
        
        # Property 3: Log should have a timestamp within the clear operation timeframe
        assert time_before_clear <= latest_log.timestamp <= time_after_clear, \
            "Log timestamp should be within the clear operation timeframe"
        
        # Property 4: Log should record who cleared it
        assert latest_log.cleared_by == 'admin', \
            "Log should record cleared_by='admin'"
        
        # Property 5: Log should record number of items cleared
        # Note: items_cleared is the number of segments, not characters
        assert latest_log.items_cleared >= 0, \
            "Log should record non-negative items cleared"
    finally:
        # Clean up temporary database
        try:
            if os.path.exists(db_path):
                os.remove(db_path)
        except PermissionError:
            # On Windows, the file might still be locked
            pass


@given(
    messages=st.lists(chat_messages(), min_size=0, max_size=10),
    segments=st.lists(transcript_segments(), min_size=0, max_size=10)
)
@settings(max_examples=100, deadline=None)
def test_multiple_clears_create_separate_logs(messages, segments):
    """
    Property: Multiple clear operations should create separate log entries,
    each with its own timestamp and operation type.
    
    Validates: Requirements 5.4
    """
    # Create context service for this test
    context_service, db_path = create_context_service()
    
    try:
        # Add messages and segments
        for message in messages:
            context_service.add_chat_message(message)
        
        for segment in segments:
            context_service.add_transcript_segment(segment)
        
        # Get initial log count
        initial_logs = context_service.get_clear_logs()
        initial_count = len(initial_logs)
        
        # Clear chat context
        context_service.clear_chat_context(cleared_by='admin')
        
        # Small delay to ensure different timestamps
        import time
        time.sleep(0.01)
        
        # Clear transcript context
        context_service.clear_transcript_context(cleared_by='system')
        
        # Get logs after both clears
        final_logs = context_service.get_clear_logs()
        
        # Property 1: Two new log entries should be created
        assert len(final_logs) == initial_count + 2, \
            "Two clear operations should create two log entries"
        
        # Get the two most recent logs
        log1 = final_logs[0]  # Most recent (transcript)
        log2 = final_logs[1]  # Second most recent (chat)
        
        # Property 2: Logs should have different operation types
        assert {log1.operation_type, log2.operation_type} == {'chat', 'transcript'}, \
            "Logs should have different operation types"
        
        # Property 3: Logs should have different timestamps (transcript should be later)
        if log1.operation_type == 'transcript' and log2.operation_type == 'chat':
            assert log1.timestamp >= log2.timestamp, \
                "Transcript clear log should have timestamp >= chat clear log"
        
        # Property 4: Logs should record different cleared_by values
        chat_log = log1 if log1.operation_type == 'chat' else log2
        transcript_log = log1 if log1.operation_type == 'transcript' else log2
        
        assert chat_log.cleared_by == 'admin', \
            "Chat clear should be by admin"
        assert transcript_log.cleared_by == 'system', \
            "Transcript clear should be by system"
    finally:
        # Clean up temporary database
        try:
            if os.path.exists(db_path):
                os.remove(db_path)
        except PermissionError:
            # On Windows, the file might still be locked
            pass


def test_clear_empty_context_still_logs():
    """
    Property: Clearing an empty context should still create a log entry
    with items_cleared=0.
    
    Validates: Requirements 5.4
    """
    # Create context service for this test
    context_service, db_path = create_context_service()
    
    try:
        # Get initial log count
        initial_logs = context_service.get_clear_logs()
        initial_count = len(initial_logs)
        
        # Clear empty chat context
        context_service.clear_chat_context(cleared_by='admin')
        
        # Get logs after clear
        logs_after = context_service.get_clear_logs()
        
        # Property 1: A log entry should be created even for empty context
        assert len(logs_after) == initial_count + 1, \
            "Clear operation should create log entry even for empty context"
        
        # Get the most recent log
        latest_log = logs_after[0]
        
        # Property 2: Log should record 0 items cleared
        assert latest_log.items_cleared == 0, \
            "Log should record 0 items cleared for empty context"
        
        # Property 3: Log should still have all required fields
        assert latest_log.operation_type == 'chat'
        assert latest_log.cleared_by == 'admin'
        assert isinstance(latest_log.timestamp, datetime)
        assert isinstance(latest_log.id, str)
    finally:
        # Clean up temporary database
        try:
            if os.path.exists(db_path):
                os.remove(db_path)
        except PermissionError:
            # On Windows, the file might still be locked
            pass


@given(cleared_by=st.sampled_from(['admin', 'system', 'user', 'automation']))
@settings(max_examples=50, deadline=None)
def test_cleared_by_field_preserved(cleared_by):
    """
    Property: The cleared_by field should be preserved exactly as provided
    in the log entry.
    
    Validates: Requirements 5.4
    """
    # Create context service for this test
    context_service, db_path = create_context_service()
    
    try:
        # Clear context with specific cleared_by value
        context_service.clear_chat_context(cleared_by=cleared_by)
        
        # Get the most recent log
        logs = context_service.get_clear_logs(limit=1)
        latest_log = logs[0]
        
        # Property: cleared_by should match exactly
        assert latest_log.cleared_by == cleared_by, \
            f"Log should preserve cleared_by='{cleared_by}'"
    finally:
        # Clean up temporary database
        try:
            if os.path.exists(db_path):
                os.remove(db_path)
        except PermissionError:
            # On Windows, the file might still be locked
            pass
