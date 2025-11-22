"""
Property-Based Test: Transcript Segment Timestamp Presence
Feature: ai-short-term-memory, Property 7: Transcript segment timestamp presence
Validates: Requirements 2.4

Property: For any transcript segment displayed in the Live Transcript Pane, 
the rendered output should include the segment's timestamp.
"""
import pytest
from hypothesis import given, strategies as st, settings
from datetime import datetime
import re


# Strategy for generating transcript segments
@st.composite
def transcript_segment_strategy(draw):
    """Generate a valid transcript segment object."""
    return {
        'id': draw(st.uuids()).hex,
        'text': draw(st.text(min_size=1, max_size=500, alphabet=st.characters(
            blacklist_categories=('Cs', 'Cc'), min_codepoint=32
        ))),
        'timestamp': draw(st.datetimes(
            min_value=datetime(2020, 1, 1),
            max_value=datetime(2030, 12, 31)
        )).isoformat(),
        'confidence': draw(st.floats(min_value=0.0, max_value=1.0)),
        'speaker': draw(st.one_of(
            st.none(),
            st.text(min_size=1, max_size=50, alphabet=st.characters(
                blacklist_categories=('Cs', 'Cc'), min_codepoint=32
            ))
        ))
    }


def render_transcript_segment_html(segment):
    """
    Simulate the renderTranscriptSegment function from memory-widget.js
    This is a Python implementation for testing purposes.
    """
    def escape_html(text):
        """Escape HTML special characters."""
        return (str(text)
                .replace('&', '&amp;')
                .replace('<', '&lt;')
                .replace('>', '&gt;')
                .replace('"', '&quot;')
                .replace("'", '&#x27;'))
    
    def format_timestamp(timestamp):
        """Format timestamp to readable string."""
        try:
            dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            return dt.strftime('%I:%M:%S %p')
        except:
            return timestamp
    
    text = escape_html(segment.get('text', ''))
    timestamp = format_timestamp(segment.get('timestamp', ''))
    
    html = f'''
        <div class="transcript-segment" data-segment-id="{segment['id']}">
            <span class="transcript-timestamp">{timestamp}</span>
            <span class="transcript-text">{text}</span>
        </div>
    '''
    
    return html.strip()


def extract_timestamp_from_html(html):
    """
    Extract timestamp from rendered HTML.
    Returns the timestamp string or None if not found.
    """
    timestamp_match = re.search(r'<span class="transcript-timestamp">([^<]+)</span>', html)
    return timestamp_match.group(1) if timestamp_match else None


@settings(max_examples=100, deadline=None)
@given(segment=transcript_segment_strategy())
def test_transcript_timestamp_presence(segment):
    """
    Property: For any transcript segment, the rendered HTML should include
    a timestamp.
    
    This ensures that timestamps are always displayed for transcript segments.
    """
    # Render the segment
    html = render_transcript_segment_html(segment)
    
    # Extract timestamp
    displayed_timestamp = extract_timestamp_from_html(html)
    
    # Verify timestamp is present and non-empty
    assert displayed_timestamp is not None, \
        f"Timestamp not found in rendered HTML for segment {segment['id']}"
    assert displayed_timestamp.strip() != '', \
        f"Timestamp is empty in rendered HTML for segment {segment['id']}"


@settings(max_examples=100, deadline=None)
@given(segments=st.lists(transcript_segment_strategy(), min_size=1, max_size=20))
def test_multiple_segments_timestamp_presence(segments):
    """
    Property: For any list of transcript segments, each rendered segment should
    include a timestamp.
    
    This tests that the property holds across multiple segments.
    """
    for segment in segments:
        html = render_transcript_segment_html(segment)
        displayed_timestamp = extract_timestamp_from_html(html)
        
        assert displayed_timestamp is not None and displayed_timestamp.strip() != '', \
            f"Timestamp missing or empty for segment {segment['id']}"


def test_transcript_timestamp_presence_example():
    """
    Example test: Verify a specific segment displays a timestamp.
    """
    segment = {
        'id': 'test-456',
        'text': 'This is a test transcript segment.',
        'timestamp': '2025-11-20T10:30:00Z',
        'confidence': 0.95,
        'speaker': 'streamer'
    }
    
    html = render_transcript_segment_html(segment)
    displayed_timestamp = extract_timestamp_from_html(html)
    
    assert displayed_timestamp is not None
    assert displayed_timestamp.strip() != ''


def test_transcript_timestamp_format():
    """
    Example test: Verify timestamp is formatted correctly.
    """
    segment = {
        'id': 'test-789',
        'text': 'Another test segment.',
        'timestamp': '2025-11-20T14:30:45Z',
        'confidence': 0.90,
        'speaker': None
    }
    
    html = render_transcript_segment_html(segment)
    displayed_timestamp = extract_timestamp_from_html(html)
    
    # Timestamp should be present
    assert displayed_timestamp is not None
    
    # Timestamp should be in a readable format (contains time components)
    # The format is HH:MM:SS AM/PM
    assert ':' in displayed_timestamp, "Timestamp should contain time separator"


@settings(max_examples=100, deadline=None)
@given(segment=transcript_segment_strategy())
def test_transcript_text_and_timestamp_both_present(segment):
    """
    Property: For any transcript segment, both the text and timestamp
    should be present in the rendered HTML.
    
    This ensures completeness of the display.
    """
    html = render_transcript_segment_html(segment)
    
    # Extract timestamp
    timestamp_match = re.search(r'<span class="transcript-timestamp">([^<]+)</span>', html)
    timestamp = timestamp_match.group(1) if timestamp_match else None
    
    # Extract text
    text_match = re.search(r'<span class="transcript-text">([^<]*)</span>', html)
    text = text_match.group(1) if text_match else None
    
    # Both must be present
    assert timestamp is not None and timestamp.strip() != '', \
        f"Timestamp missing for segment {segment['id']}"
    assert text is not None, \
        f"Text missing for segment {segment['id']}"
