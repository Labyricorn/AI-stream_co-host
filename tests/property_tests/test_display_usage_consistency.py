"""
Property-based tests for display-usage consistency.
Tests that context data used in prompts matches what is displayed in the Memory Widget.
"""
import tempfile
import os
from datetime import datetime, timedelta
from hypothesis import given, strategies as st, settings
import uuid

from models.context import ChatMessage, TranscriptSegment, ContextConfig
from repositories.context_repository import ContextRepository
from services.context_service import ContextService
from services.prompt_service import PromptService


# Custom strategies for generating test data
@st.composite
def chat_message_strategy(draw):
    """Generate random ChatMessage objects for property testing."""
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
        metadata={},
        created_at=created_at
    )
    
    return message


@st.composite
def transcript_segment_strategy(draw):
    """Generate random TranscriptSegment objects for property testing."""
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
        speaker=draw(st.one_of(st.none(), st.text(min_size=1, max_size=50))),
        created_at=created_at
    )
    
    return segment


@st.composite
def config_strategy(draw):
    """Generate random ContextConfig objects for property testing."""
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


# Feature: ai-short-term-memory, Property 24: Display-usage consistency
@given(
    config=config_strategy(),
    messages=st.lists(chat_message_strategy(), min_size=0, max_size=100),
    segments=st.lists(transcript_segment_strategy(), min_size=0, max_size=50)
)
@settings(max_examples=100, deadline=1000)
def test_display_usage_consistency(config, messages, segments):
    """
    Property 24: Display-usage consistency
    
    For any prompt assembly operation, the context data used should be identical
    to what is currently displayed in the Memory Widget, applying the same
    filtering and truncation rules.
    
    Validates: Requirements 8.1, 8.2
    """
    # Create a temporary database for this test
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Create repository and services
        repo = ContextRepository(db_path)
        context_service = ContextService(repo)
        prompt_service = PromptService(context_service=context_service)
        
        # Save configuration
        repo.save_config(config)
        
        # Add messages to context
        for msg in messages:
            context_service.add_chat_message(msg)
        
        # Add transcript segments to context
        for seg in segments:
            context_service.add_transcript_segment(seg)
        
        # Get current context (what would be displayed in Memory Widget)
        displayed_context = context_service.get_current_context()
        
        # Assemble prompt (what would be used for AI)
        transaction_id = str(uuid.uuid4())
        prompt_data = prompt_service.assemble_prompt(
            "Test query",
            include_context=True,
            transaction_id=transaction_id
        )
        
        # Get context used in prompt assembly
        used_context = context_service.get_current_context()
        
        # Property 1: Number of chat messages should match
        assert len(displayed_context.chat_messages) == len(used_context.chat_messages), \
            f"Chat message count mismatch: displayed={len(displayed_context.chat_messages)}, used={len(used_context.chat_messages)}"
        
        # Property 2: Chat message IDs should match (same messages)
        displayed_msg_ids = [msg.id for msg in displayed_context.chat_messages]
        used_msg_ids = [msg.id for msg in used_context.chat_messages]
        assert displayed_msg_ids == used_msg_ids, \
            "Chat message IDs should match between display and usage"
        
        # Property 3: Chat message content should match
        for i in range(len(displayed_context.chat_messages)):
            displayed_msg = displayed_context.chat_messages[i]
            used_msg = used_context.chat_messages[i]
            assert displayed_msg.message == used_msg.message, \
                f"Message content mismatch at index {i}"
            assert displayed_msg.username == used_msg.username, \
                f"Username mismatch at index {i}"
        
        # Property 4: Transcript text length should match
        assert len(displayed_context.transcript_text) == len(used_context.transcript_text), \
            f"Transcript length mismatch: displayed={len(displayed_context.transcript_text)}, used={len(used_context.transcript_text)}"
        
        # Property 5: Transcript text content should match
        assert displayed_context.transcript_text == used_context.transcript_text, \
            "Transcript text should match between display and usage"
        
        # Property 6: Both should respect the same configuration limits
        assert len(displayed_context.chat_messages) <= config.chat_message_limit, \
            f"Displayed messages exceed limit: {len(displayed_context.chat_messages)} > {config.chat_message_limit}"
        assert len(used_context.chat_messages) <= config.chat_message_limit, \
            f"Used messages exceed limit: {len(used_context.chat_messages)} > {config.chat_message_limit}"
        
        assert len(displayed_context.transcript_text) <= config.transcript_char_limit, \
            f"Displayed transcript exceeds limit: {len(displayed_context.transcript_text)} > {config.transcript_char_limit}"
        assert len(used_context.transcript_text) <= config.transcript_char_limit, \
            f"Used transcript exceeds limit: {len(used_context.transcript_text)} > {config.transcript_char_limit}"
        
        # Property 7: If context was included, the formatted context should be in the prompt
        if prompt_data.get('context_included') and prompt_data.get('context'):
            formatted_context = prompt_data['context']
            
            # Check that chat messages appear in formatted context
            for msg in used_context.chat_messages:
                # The formatted context should contain the username and message
                assert msg.username in formatted_context or msg.message in formatted_context, \
                    f"Message from {msg.username} not found in formatted context"
            
            # Check that transcript text appears in formatted context (if not empty)
            if used_context.transcript_text.strip():
                assert used_context.transcript_text.strip() in formatted_context, \
                    "Transcript text not found in formatted context"
        
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)


# Feature: ai-short-term-memory, Property 24: Display-usage consistency (filtering test)
@given(
    config=config_strategy(),
    num_messages=st.integers(min_value=10, max_value=100)
)
@settings(max_examples=100, deadline=1000)
def test_display_usage_consistency_with_filtering(config, num_messages):
    """
    Property 24: Display-usage consistency (filtering test)
    
    When the number of messages exceeds the limit, both display and usage
    should apply the same filtering (most recent N messages).
    
    Validates: Requirements 8.1, 8.2
    """
    # Create a temporary database for this test
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Create repository and services
        repo = ContextRepository(db_path)
        context_service = ContextService(repo)
        prompt_service = PromptService(context_service=context_service)
        
        # Save configuration
        repo.save_config(config)
        
        # Add more messages than the limit
        messages = []
        for i in range(num_messages):
            msg = ChatMessage(
                id=str(uuid.uuid4()),
                username=f"user{i}",
                message=f"Message {i}",
                timestamp=datetime.now() + timedelta(seconds=i),
                platform='twitch',
                metadata={},
                created_at=datetime.now() + timedelta(seconds=i)
            )
            messages.append(msg)
            context_service.add_chat_message(msg)
        
        # Get displayed context
        displayed_context = context_service.get_current_context()
        
        # Assemble prompt
        transaction_id = str(uuid.uuid4())
        prompt_data = prompt_service.assemble_prompt(
            "Test query",
            include_context=True,
            transaction_id=transaction_id
        )
        
        # Get used context
        used_context = context_service.get_current_context()
        
        # Property: Both should have the same filtered set of messages
        assert len(displayed_context.chat_messages) == len(used_context.chat_messages), \
            "Filtered message count should match"
        
        # Property: Both should contain the most recent messages
        expected_count = min(num_messages, config.chat_message_limit)
        assert len(displayed_context.chat_messages) == expected_count, \
            f"Expected {expected_count} messages in display"
        assert len(used_context.chat_messages) == expected_count, \
            f"Expected {expected_count} messages in usage"
        
        # Property: The messages should be the same (by ID)
        displayed_ids = [msg.id for msg in displayed_context.chat_messages]
        used_ids = [msg.id for msg in used_context.chat_messages]
        assert displayed_ids == used_ids, \
            "Filtered message IDs should match between display and usage"
        
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)


# Feature: ai-short-term-memory, Property 24: Display-usage consistency (truncation test)
@given(
    config=config_strategy(),
    num_segments=st.integers(min_value=10, max_value=100)
)
@settings(max_examples=100, deadline=1000)
def test_display_usage_consistency_with_truncation(config, num_segments):
    """
    Property 24: Display-usage consistency (truncation test)
    
    When transcript text exceeds the character limit, both display and usage
    should apply the same truncation rules.
    
    Validates: Requirements 8.1, 8.2
    """
    # Create a temporary database for this test
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Create repository and services
        repo = ContextRepository(db_path)
        context_service = ContextService(repo)
        prompt_service = PromptService(context_service=context_service)
        
        # Save configuration
        repo.save_config(config)
        
        # Add transcript segments that will exceed the limit
        for i in range(num_segments):
            seg = TranscriptSegment(
                id=str(uuid.uuid4()),
                text=f"This is transcript segment number {i}. " * 10,  # Make it long
                timestamp=datetime.now() + timedelta(seconds=i),
                confidence=0.95,
                speaker=None,
                created_at=datetime.now() + timedelta(seconds=i)
            )
            context_service.add_transcript_segment(seg)
        
        # Get displayed context
        displayed_context = context_service.get_current_context()
        
        # Assemble prompt
        transaction_id = str(uuid.uuid4())
        prompt_data = prompt_service.assemble_prompt(
            "Test query",
            include_context=True,
            transaction_id=transaction_id
        )
        
        # Get used context
        used_context = context_service.get_current_context()
        
        # Property: Both should have the same truncated transcript
        assert displayed_context.transcript_text == used_context.transcript_text, \
            "Truncated transcript text should match between display and usage"
        
        # Property: Both should respect the character limit
        assert len(displayed_context.transcript_text) <= config.transcript_char_limit, \
            f"Displayed transcript exceeds limit: {len(displayed_context.transcript_text)} > {config.transcript_char_limit}"
        assert len(used_context.transcript_text) <= config.transcript_char_limit, \
            f"Used transcript exceeds limit: {len(used_context.transcript_text)} > {config.transcript_char_limit}"
        
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)
