"""
Property-based tests for configuration affects prompt assembly.
Tests that configuration changes affect how context is retrieved for prompt assembly.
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


# Feature: ai-short-term-memory, Property 13: Configuration affects prompt assembly
@given(
    initial_config=config_strategy(),
    updated_config=config_strategy(),
    num_messages=st.integers(min_value=20, max_value=100),
    num_segments=st.integers(min_value=10, max_value=50)
)
@settings(max_examples=100, deadline=3000)
def test_configuration_affects_prompt_assembly(initial_config, updated_config, num_messages, num_segments):
    """
    Property 13: Configuration affects prompt assembly
    
    For any context configuration change, subsequent prompt assemblies should
    retrieve context using the new limits.
    
    Validates: Requirements 4.5
    """
    # Create a temporary database for this test
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Create repository and services
        repo = ContextRepository(db_path)
        context_service = ContextService(repo)
        prompt_service = PromptService(context_service=context_service)
        
        # Set initial configuration
        repo.save_config(initial_config)
        
        # Add many messages (more than any limit)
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
        
        # Add many transcript segments (more than any limit)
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
        
        # Assemble prompt with initial configuration
        transaction_id_1 = str(uuid.uuid4())
        prompt_data_1 = prompt_service.assemble_prompt(
            "Test query 1",
            include_context=True,
            transaction_id=transaction_id_1
        )
        
        # Get context used with initial config
        context_1 = context_service.get_current_context()
        
        # Update configuration
        context_service.update_config(updated_config)
        
        # Assemble prompt with updated configuration
        transaction_id_2 = str(uuid.uuid4())
        prompt_data_2 = prompt_service.assemble_prompt(
            "Test query 2",
            include_context=True,
            transaction_id=transaction_id_2
        )
        
        # Get context used with updated config
        context_2 = context_service.get_current_context()
        
        # Property 1: Context retrieved should respect initial config limits
        assert len(context_1.chat_messages) <= initial_config.chat_message_limit, \
            f"Initial context messages {len(context_1.chat_messages)} exceeds initial limit {initial_config.chat_message_limit}"
        assert len(context_1.transcript_text) <= initial_config.transcript_char_limit, \
            f"Initial context transcript {len(context_1.transcript_text)} exceeds initial limit {initial_config.transcript_char_limit}"
        
        # Property 2: Context retrieved should respect updated config limits
        assert len(context_2.chat_messages) <= updated_config.chat_message_limit, \
            f"Updated context messages {len(context_2.chat_messages)} exceeds updated limit {updated_config.chat_message_limit}"
        assert len(context_2.transcript_text) <= updated_config.transcript_char_limit, \
            f"Updated context transcript {len(context_2.transcript_text)} exceeds updated limit {updated_config.transcript_char_limit}"
        
        # Property 3: If limits changed, the context should reflect the change
        if initial_config.chat_message_limit != updated_config.chat_message_limit:
            # When we have enough messages, the count should match the limit
            expected_count_1 = min(num_messages, initial_config.chat_message_limit)
            expected_count_2 = min(num_messages, updated_config.chat_message_limit)
            
            assert len(context_1.chat_messages) == expected_count_1, \
                f"Initial context should have {expected_count_1} messages, got {len(context_1.chat_messages)}"
            assert len(context_2.chat_messages) == expected_count_2, \
                f"Updated context should have {expected_count_2} messages, got {len(context_2.chat_messages)}"
            
            # If the limits are different, the message counts should be different
            if expected_count_1 != expected_count_2:
                assert len(context_1.chat_messages) != len(context_2.chat_messages), \
                    "Message counts should differ when limits differ"
        
        # Property 4: Configuration change should be reflected in subsequent retrievals
        current_config = context_service.get_config()
        assert current_config.chat_message_limit == updated_config.chat_message_limit, \
            "Current config should reflect updated chat limit"
        assert current_config.transcript_char_limit == updated_config.transcript_char_limit, \
            "Current config should reflect updated transcript limit"
        
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)


# Feature: ai-short-term-memory, Property 13: Configuration affects prompt assembly (immediate effect)
@given(
    num_messages=st.integers(min_value=30, max_value=60)
)
@settings(max_examples=100, deadline=1000)
def test_configuration_immediate_effect_on_prompt(num_messages):
    """
    Property 13: Configuration affects prompt assembly (immediate effect)
    
    Configuration changes should take effect immediately for the next prompt assembly.
    
    Validates: Requirements 4.5
    """
    # Create a temporary database for this test
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Create repository and services
        repo = ContextRepository(db_path)
        context_service = ContextService(repo)
        prompt_service = PromptService(context_service=context_service)
        
        # Set initial configuration with small limit
        small_config = ContextConfig(
            chat_message_limit=10,
            transcript_char_limit=500
        )
        repo.save_config(small_config)
        
        # Add many messages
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
            context_service.add_chat_message(msg)
        
        # Assemble prompt with small limit
        transaction_id_1 = str(uuid.uuid4())
        prompt_data_1 = prompt_service.assemble_prompt(
            "Test query 1",
            include_context=True,
            transaction_id=transaction_id_1
        )
        context_1 = context_service.get_current_context()
        
        # Update to large limit
        large_config = ContextConfig(
            chat_message_limit=40,
            transcript_char_limit=500
        )
        context_service.update_config(large_config)
        
        # Immediately assemble another prompt
        transaction_id_2 = str(uuid.uuid4())
        prompt_data_2 = prompt_service.assemble_prompt(
            "Test query 2",
            include_context=True,
            transaction_id=transaction_id_2
        )
        context_2 = context_service.get_current_context()
        
        # Property: The second prompt should use the new limit immediately
        assert len(context_1.chat_messages) == 10, \
            f"First prompt should use small limit (10), got {len(context_1.chat_messages)}"
        
        expected_count_2 = min(num_messages, 40)
        assert len(context_2.chat_messages) == expected_count_2, \
            f"Second prompt should use large limit ({expected_count_2}), got {len(context_2.chat_messages)}"
        
        # Property: The counts should be different (proving immediate effect)
        assert len(context_1.chat_messages) != len(context_2.chat_messages), \
            "Configuration change should have immediate effect on prompt assembly"
        
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)


# Feature: ai-short-term-memory, Property 13: Configuration affects prompt assembly (transcript limit)
@given(
    num_segments=st.integers(min_value=20, max_value=100)
)
@settings(max_examples=100, deadline=1000)
def test_configuration_affects_transcript_in_prompt(num_segments):
    """
    Property 13: Configuration affects prompt assembly (transcript limit)
    
    Transcript character limit changes should affect prompt assembly.
    
    Validates: Requirements 4.5
    """
    # Create a temporary database for this test
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Create repository and services
        repo = ContextRepository(db_path)
        context_service = ContextService(repo)
        prompt_service = PromptService(context_service=context_service)
        
        # Set initial configuration with small transcript limit
        small_config = ContextConfig(
            chat_message_limit=15,
            transcript_char_limit=500
        )
        repo.save_config(small_config)
        
        # Add many transcript segments
        for i in range(num_segments):
            seg = TranscriptSegment(
                id=str(uuid.uuid4()),
                text=f"This is transcript segment number {i}. " * 10,  # ~400 chars each
                timestamp=datetime.now() + timedelta(seconds=i),
                confidence=0.95,
                speaker=None,
                created_at=datetime.now() + timedelta(seconds=i)
            )
            context_service.add_transcript_segment(seg)
        
        # Assemble prompt with small limit
        transaction_id_1 = str(uuid.uuid4())
        prompt_data_1 = prompt_service.assemble_prompt(
            "Test query 1",
            include_context=True,
            transaction_id=transaction_id_1
        )
        context_1 = context_service.get_current_context()
        
        # Update to large transcript limit
        large_config = ContextConfig(
            chat_message_limit=15,
            transcript_char_limit=3000
        )
        context_service.update_config(large_config)
        
        # Assemble prompt with large limit
        transaction_id_2 = str(uuid.uuid4())
        prompt_data_2 = prompt_service.assemble_prompt(
            "Test query 2",
            include_context=True,
            transaction_id=transaction_id_2
        )
        context_2 = context_service.get_current_context()
        
        # Property: Both should respect their respective limits
        assert len(context_1.transcript_text) <= 500, \
            f"First prompt transcript {len(context_1.transcript_text)} exceeds small limit 500"
        assert len(context_2.transcript_text) <= 3000, \
            f"Second prompt transcript {len(context_2.transcript_text)} exceeds large limit 3000"
        
        # Property: The second prompt should have more transcript text (if enough segments exist)
        # Only assert if we have enough data to exceed the small limit
        total_text_length = sum(len(f"This is transcript segment number {i}. " * 10) for i in range(num_segments))
        if total_text_length > 500:
            assert len(context_2.transcript_text) >= len(context_1.transcript_text), \
                "Larger limit should allow more or equal transcript text"
        
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)
