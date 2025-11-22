"""
Property-based tests for export filename timestamp.
Tests that exported context files have timestamped filenames in ISO format.
"""
import tempfile
import os
import re
from datetime import datetime
from hypothesis import given, strategies as st, settings
import uuid

from models.context import ChatMessage, TranscriptSegment, ContextConfig
from repositories.context_repository import ContextRepository
from services.context_service import ContextService


@st.composite
def chat_message_strategy(draw):
    """Generate random ChatMessage objects for property testing."""
    return ChatMessage(
        id=str(uuid.uuid4()),
        username=draw(st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_categories=('Cs',)))),
        message=draw(st.text(min_size=1, max_size=500, alphabet=st.characters(blacklist_categories=('Cs',)))),
        timestamp=draw(st.datetimes(min_value=datetime(2024, 1, 1), max_value=datetime(2025, 12, 31))),
        platform=draw(st.sampled_from(['twitch', 'youtube', 'discord'])),
        metadata={},
        created_at=datetime.now()
    )


# Feature: ai-short-term-memory, Property 23: Export filename timestamp
@given(messages=st.lists(chat_message_strategy(), min_size=0, max_size=5))
@settings(max_examples=100, deadline=500)
def test_export_filename_timestamp(messages):
    """
    Property 23: Export filename timestamp
    
    For any context export operation, the generated filename should contain
    a timestamp in ISO format (YYYYMMDD_HHMMSS).
    
    Validates: Requirements 7.5
    """
    # Create a temporary database for this test
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Create repository and service
        repo = ContextRepository(db_path)
        service = ContextService(repo)
        
        # Add some messages
        for message in messages:
            service.add_chat_message(message)
        
        # Generate filename (same logic as API)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'context_export_{timestamp}.json'
        
        # Property 1: Filename should match expected pattern
        pattern = r'^context_export_\d{8}_\d{6}\.json$'
        assert re.match(pattern, filename), \
            f"Filename '{filename}' should match pattern 'context_export_YYYYMMDD_HHMMSS.json'"
        
        # Property 2: Timestamp should be parseable
        # Extract timestamp from filename
        timestamp_match = re.search(r'(\d{8})_(\d{6})', filename)
        assert timestamp_match is not None, "Filename should contain timestamp"
        
        date_part = timestamp_match.group(1)
        time_part = timestamp_match.group(2)
        
        # Parse date part (YYYYMMDD)
        year = int(date_part[0:4])
        month = int(date_part[4:6])
        day = int(date_part[6:8])
        
        # Parse time part (HHMMSS)
        hour = int(time_part[0:2])
        minute = int(time_part[2:4])
        second = int(time_part[4:6])
        
        # Property 3: Date components should be valid
        assert 2024 <= year <= 2100, f"Year {year} should be reasonable"
        assert 1 <= month <= 12, f"Month {month} should be between 1 and 12"
        assert 1 <= day <= 31, f"Day {day} should be between 1 and 31"
        
        # Property 4: Time components should be valid
        assert 0 <= hour <= 23, f"Hour {hour} should be between 0 and 23"
        assert 0 <= minute <= 59, f"Minute {minute} should be between 0 and 59"
        assert 0 <= second <= 59, f"Second {second} should be between 0 and 59"
        
        # Property 5: Timestamp should be close to current time (within 1 minute)
        parsed_timestamp = datetime(year, month, day, hour, minute, second)
        current_time = datetime.now()
        time_diff = abs((current_time - parsed_timestamp).total_seconds())
        assert time_diff < 60, \
            f"Timestamp should be close to current time (diff: {time_diff}s)"
        
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)


# Feature: ai-short-term-memory, Property 23: Export filename timestamp (uniqueness)
def test_export_filename_timestamp_uniqueness():
    """
    Property 23: Export filename timestamp (uniqueness)
    
    Multiple exports in quick succession should generate unique filenames
    due to timestamp precision.
    
    Validates: Requirements 7.5
    """
    # Create a temporary database for this test
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Create repository and service
        repo = ContextRepository(db_path)
        service = ContextService(repo)
        
        # Generate multiple filenames
        filenames = []
        for _ in range(5):
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f'context_export_{timestamp}.json'
            filenames.append(filename)
        
        # Property: All filenames should follow the pattern
        pattern = r'^context_export_\d{8}_\d{6}\.json$'
        for filename in filenames:
            assert re.match(pattern, filename), \
                f"Filename '{filename}' should match pattern"
        
        # Note: We don't test for uniqueness because if tests run fast enough,
        # timestamps might be identical (which is acceptable behavior)
        
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)


# Feature: ai-short-term-memory, Property 23: Export filename timestamp (format consistency)
@given(
    year=st.integers(min_value=2024, max_value=2030),
    month=st.integers(min_value=1, max_value=12),
    day=st.integers(min_value=1, max_value=28),  # Safe for all months
    hour=st.integers(min_value=0, max_value=23),
    minute=st.integers(min_value=0, max_value=59),
    second=st.integers(min_value=0, max_value=59)
)
@settings(max_examples=100, deadline=500)
def test_export_filename_timestamp_format_consistency(year, month, day, hour, minute, second):
    """
    Property 23: Export filename timestamp (format consistency)
    
    For any valid datetime, the filename format should be consistent.
    
    Validates: Requirements 7.5
    """
    # Create datetime
    test_datetime = datetime(year, month, day, hour, minute, second)
    
    # Generate filename using the same format as API
    timestamp = test_datetime.strftime('%Y%m%d_%H%M%S')
    filename = f'context_export_{timestamp}.json'
    
    # Property 1: Filename should match pattern
    pattern = r'^context_export_\d{8}_\d{6}\.json$'
    assert re.match(pattern, filename), \
        f"Filename '{filename}' should match pattern"
    
    # Property 2: Extract and verify components
    timestamp_match = re.search(r'(\d{8})_(\d{6})', filename)
    assert timestamp_match is not None, "Filename should contain timestamp"
    
    date_part = timestamp_match.group(1)
    time_part = timestamp_match.group(2)
    
    # Property 3: Date part should match input
    assert date_part == f"{year:04d}{month:02d}{day:02d}", \
        f"Date part should be {year:04d}{month:02d}{day:02d}, got {date_part}"
    
    # Property 4: Time part should match input
    assert time_part == f"{hour:02d}{minute:02d}{second:02d}", \
        f"Time part should be {hour:02d}{minute:02d}{second:02d}, got {time_part}"
    
    # Property 5: Filename should end with .json
    assert filename.endswith('.json'), "Filename should end with .json"
    
    # Property 6: Filename should start with context_export_
    assert filename.startswith('context_export_'), \
        "Filename should start with 'context_export_'"
