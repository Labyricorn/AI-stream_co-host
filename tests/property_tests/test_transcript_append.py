"""
Property test for transcript append behavior.

Feature: ai-short-term-memory, Property 5: Transcript append behavior
Validates: Requirements 2.2

Property: For any current transcript buffer and new transcript segment,
appending the segment should result in the transcript containing both
the original text and the new segment text.
"""
import pytest
from hypothesis import given, strategies as st, settings
from datetime import datetime, timedelta
import uuid
import tempfile
import os

from models.context import TranscriptSegment, ContextConfig
from repositories.context_repository import ContextRepository
from services.context_service import ContextService


# Strategy for generating transcript segments
@st.composite
def transcript_segment_strategy(draw):
    """Generate a random TranscriptSegment."""
    return TranscriptSegment(
        id=str(uuid.uuid4()),
        text=draw(st.text(min_size=1, max_size=100, alphabet=st.characters(blacklist_characters='\x00'))),
        timestamp=datetime.now() + timedelta(seconds=draw(st.integers(min_value=0, max_value=1000))),
        confidence=draw(st.floats(min_value=0.0, max_value=1.0)),
        speaker=draw(st.one_of(st.none(), st.text(min_size=1, max_size=20, alphabet=st.characters(blacklist_characters='\x00')))),
        created_at=datetime.now() + timedelta(seconds=draw(st.integers(min_value=0, max_value=1000)))
    )


@given(
    num_initial_segments=st.integers(min_value=0, max_value=20),
    num_new_segments=st.integers(min_value=1, max_value=10),
    char_limit=st.integers(min_value=500, max_value=5000)
)
@settings(max_examples=100, deadline=None)
def test_transcript_append_behavior(num_initial_segments, num_new_segments, char_limit):
    """
    Property: For any current transcript buffer and new transcript segment,
    appending the segment should result in the transcript containing both
    the original text and the new segment text.
    
    Feature: ai-short-term-memory, Property 5: Transcript append behavior
    Validates: Requirements 2.2
    """
    # Create temporary database
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Initialize repository and service
        repository = ContextRepository(db_path)
        service = ContextService(repository, socket_server=None)
        
        # Set configuration with large char limit to avoid trimming
        config = ContextConfig(
            chat_message_limit=15,
            transcript_char_limit=char_limit,
            updated_by='test'
        )
        service.update_config(config)
        
        # Add initial segments
        initial_segments = []
        for i in range(num_initial_segments):
            segment = TranscriptSegment(
                id=str(uuid.uuid4()),
                text=f"Initial segment {i}. ",
                timestamp=datetime.now() + timedelta(seconds=i),
                confidence=0.95,
                speaker='streamer',
                created_at=datetime.now() + timedelta(seconds=i)
            )
            service.add_transcript_segment(segment)
            initial_segments.append(segment)
        
        # Get transcript before adding new segments
        context_before = service.get_current_context()
        transcript_before = context_before.transcript_text
        segments_before = context_before.transcript_segments
        
        # Add new segments
        new_segments = []
        for i in range(num_new_segments):
            segment = TranscriptSegment(
                id=str(uuid.uuid4()),
                text=f"New segment {i}. ",
                timestamp=datetime.now() + timedelta(seconds=num_initial_segments + i),
                confidence=0.95,
                speaker='streamer',
                created_at=datetime.now() + timedelta(seconds=num_initial_segments + i)
            )
            service.add_transcript_segment(segment)
            new_segments.append(segment)
        
        # Get transcript after adding new segments
        context_after = service.get_current_context()
        transcript_after = context_after.transcript_text
        segments_after = context_after.transcript_segments
        
        # Calculate expected total text
        all_segments = initial_segments + new_segments
        expected_text_parts = [seg.text for seg in all_segments]
        expected_total_text = ' '.join(expected_text_parts)
        
        # Property 1: If total text is under limit, transcript should contain all text
        if len(expected_total_text) <= char_limit:
            # All segments should be present
            assert len(segments_after) == len(all_segments), \
                f"Not all segments present: {len(segments_after)} != {len(all_segments)}"
            
            # Transcript should contain all text
            assert transcript_after == expected_total_text, \
                "Transcript does not contain all expected text"
            
            # All segment IDs should be present
            expected_ids = {seg.id for seg in all_segments}
            actual_ids = {seg.id for seg in segments_after}
            assert actual_ids == expected_ids, \
                "Segment IDs do not match expected"
        
        # Property 2: New segments should be appended (appear after initial segments)
        # Find new segment IDs in the result
        new_segment_ids = {seg.id for seg in new_segments}
        
        # At least some new segments should be present (unless trimmed)
        new_segments_in_result = [seg for seg in segments_after if seg.id in new_segment_ids]
        
        if len(transcript_after) > 0:
            # If there's any transcript, and we added segments, at least one should be there
            # (unless everything was trimmed, which shouldn't happen with our limits)
            if len(expected_total_text) <= char_limit:
                assert len(new_segments_in_result) > 0, \
                    "No new segments found in transcript after append"
        
        # Property 3: Transcript length should not exceed char limit
        assert len(transcript_after) <= char_limit, \
            f"Transcript exceeds char limit: {len(transcript_after)} > {char_limit}"
        
        # Property 4: If we're under the limit, transcript should grow
        if len(transcript_before) + sum(len(seg.text) for seg in new_segments) + len(new_segments) <= char_limit:
            # Account for spaces between segments
            expected_min_length = len(transcript_before)
            if len(transcript_before) > 0 and len(new_segments) > 0:
                expected_min_length += 1  # At least one space
            
            assert len(transcript_after) >= expected_min_length, \
                f"Transcript did not grow as expected: {len(transcript_after)} < {expected_min_length}"
    
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)
