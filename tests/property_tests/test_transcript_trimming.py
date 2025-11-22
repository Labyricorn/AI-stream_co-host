"""
Property test for transcript buffer trimming.

Feature: ai-short-term-memory, Property 6: Transcript buffer trimming
Validates: Requirements 2.3

Property: For any transcript buffer that exceeds the character limit,
trimming should result in text under the limit that maintains complete
segment boundaries.
"""
import pytest
from hypothesis import given, strategies as st, settings, assume
from datetime import datetime, timedelta
import uuid
import tempfile
import os

from models.context import TranscriptSegment, ContextConfig
from repositories.context_repository import ContextRepository
from services.context_service import ContextService


@given(
    num_segments=st.integers(min_value=10, max_value=50),
    segment_length=st.integers(min_value=20, max_value=100),
    char_limit=st.integers(min_value=500, max_value=2000)
)
@settings(max_examples=100, deadline=None)
def test_transcript_buffer_trimming(num_segments, segment_length, char_limit):
    """
    Property: For any transcript buffer that exceeds the character limit,
    trimming should result in text under the limit that maintains complete
    segment boundaries.
    
    Feature: ai-short-term-memory, Property 6: Transcript buffer trimming
    Validates: Requirements 2.3
    """
    # Create temporary database
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Initialize repository and service
        repository = ContextRepository(db_path)
        service = ContextService(repository, socket_server=None)
        
        # Set configuration with specific char limit
        config = ContextConfig(
            chat_message_limit=15,
            transcript_char_limit=char_limit,
            updated_by='test'
        )
        service.update_config(config)
        
        # Add segments that will exceed the limit
        segments = []
        total_text_length = 0
        
        for i in range(num_segments):
            # Create segment with controlled length
            text = f"Segment {i}: " + "x" * segment_length
            segment = TranscriptSegment(
                id=str(uuid.uuid4()),
                text=text,
                timestamp=datetime.now() + timedelta(seconds=i),
                confidence=0.95,
                speaker='streamer',
                created_at=datetime.now() + timedelta(seconds=i)
            )
            service.add_transcript_segment(segment)
            segments.append(segment)
            total_text_length += len(text)
        
        # Assume we've exceeded the limit (otherwise test is not interesting)
        # Account for spaces between segments
        expected_total_with_spaces = total_text_length + (num_segments - 1)
        assume(expected_total_with_spaces > char_limit)
        
        # Get current context
        context = service.get_current_context()
        transcript_text = context.transcript_text
        transcript_segments = context.transcript_segments
        
        # Property 1: Transcript length should not exceed char limit
        assert len(transcript_text) <= char_limit, \
            f"Transcript exceeds char limit: {len(transcript_text)} > {char_limit}"
        
        # Property 2: All segments in the result should be complete (not truncated)
        # Check that each segment's text appears in full in the transcript
        for segment in transcript_segments:
            # The segment text should appear in the transcript
            # (accounting for spaces between segments)
            assert segment.text in transcript_text or \
                   transcript_text.endswith(segment.text.rstrip()), \
                f"Segment text not found complete in transcript: {segment.text[:50]}..."
        
        # Property 3: Segments should be the most recent ones (FIFO trimming)
        # The segments in the result should be from the end of our added segments
        result_segment_ids = {seg.id for seg in transcript_segments}
        
        # Find which of our original segments are in the result
        segments_in_result = [seg for seg in segments if seg.id in result_segment_ids]
        
        # These should be the most recent segments
        if len(segments_in_result) > 0:
            # Get the indices of segments in result
            indices_in_result = [segments.index(seg) for seg in segments_in_result]
            
            # Check that they form a contiguous block at the end
            if len(indices_in_result) > 1:
                indices_in_result.sort()
                # Should be consecutive
                for i in range(len(indices_in_result) - 1):
                    assert indices_in_result[i + 1] == indices_in_result[i] + 1, \
                        "Segments in result are not consecutive (trimming not FIFO)"
                
                # Should end at the last segment
                assert indices_in_result[-1] == len(segments) - 1, \
                    "Result does not include the most recent segment"
        
        # Property 4: Reconstructed text from segments should match transcript_text
        reconstructed = ' '.join(seg.text for seg in transcript_segments)
        assert reconstructed == transcript_text, \
            "Reconstructed text from segments does not match transcript_text"
        
        # Property 5: If we have any segments, total length should be close to limit
        # (efficient use of buffer space)
        if len(transcript_segments) > 0:
            # We should be using most of the available space
            # (within one segment's worth of space)
            max_segment_length = max(len(seg.text) for seg in transcript_segments)
            assert len(transcript_text) >= char_limit - max_segment_length - 1, \
                f"Buffer not efficiently used: {len(transcript_text)} << {char_limit}"
    
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)
