"""
Unit tests for TransactionRepository.
Tests CRUD operations and query methods.
"""
import tempfile
import os
from datetime import datetime, timedelta
import uuid
import pytest

from models.transaction import Transaction
from repositories.transaction_repository import TransactionRepository


@pytest.fixture
def temp_db():
    """Create a temporary database for testing."""
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    yield db_path
    
    # Clean up
    if os.path.exists(db_path):
        os.unlink(db_path)


@pytest.fixture
def repo(temp_db):
    """Create a TransactionRepository instance."""
    return TransactionRepository(temp_db)


@pytest.fixture
def sample_transaction():
    """Create a sample transaction for testing."""
    now = datetime(2025, 1, 1, 12, 0, 0)
    return Transaction(
        id=str(uuid.uuid4()),
        created_at=now,
        updated_at=now,
        status='pending',
        trigger_source='twitch_chat',
        trigger_user='test_user',
        trigger_message='!askbot What is Python?',
        trigger_timestamp=now,
        trigger_metadata={'platform': 'twitch', 'channel': 'test_channel'},
    )


def test_create_transaction(repo, sample_transaction):
    """Test transaction creation with unique IDs."""
    # Create transaction
    transaction_id = repo.create(sample_transaction)
    
    # Verify ID is returned
    assert transaction_id == sample_transaction.id
    
    # Verify transaction can be retrieved
    retrieved = repo.get_by_id(transaction_id)
    assert retrieved is not None
    assert retrieved.id == sample_transaction.id
    assert retrieved.trigger_user == 'test_user'
    assert retrieved.trigger_message == '!askbot What is Python?'


def test_create_multiple_transactions_with_unique_ids(repo):
    """Test that multiple transactions have unique IDs."""
    now = datetime(2025, 1, 1, 12, 0, 0)
    
    # Create multiple transactions
    ids = []
    for i in range(5):
        transaction = Transaction(
            id=str(uuid.uuid4()),
            created_at=now + timedelta(seconds=i),
            updated_at=now + timedelta(seconds=i),
            status='pending',
            trigger_source='twitch_chat',
            trigger_user=f'user_{i}',
            trigger_message=f'Message {i}',
            trigger_timestamp=now + timedelta(seconds=i),
        )
        transaction_id = repo.create(transaction)
        ids.append(transaction_id)
    
    # Verify all IDs are unique
    assert len(ids) == len(set(ids))


def test_get_by_id(repo, sample_transaction):
    """Test transaction retrieval by ID."""
    # Create transaction
    repo.create(sample_transaction)
    
    # Retrieve by ID
    retrieved = repo.get_by_id(sample_transaction.id)
    
    # Verify retrieval
    assert retrieved is not None
    assert retrieved.id == sample_transaction.id
    assert retrieved.status == 'pending'
    assert retrieved.trigger_source == 'twitch_chat'


def test_get_by_id_not_found(repo):
    """Test retrieval of non-existent transaction."""
    retrieved = repo.get_by_id('non-existent-id')
    assert retrieved is None


def test_update_transaction(repo, sample_transaction):
    """Test updating transaction fields."""
    # Create transaction
    repo.create(sample_transaction)
    
    # Update transaction
    updates = {
        'status': 'completed',
        'ai_response_raw': 'Python is a programming language.',
        'processing_duration_ms': 1500
    }
    repo.update(sample_transaction.id, updates)
    
    # Retrieve and verify updates
    retrieved = repo.get_by_id(sample_transaction.id)
    assert retrieved.status == 'completed'
    assert retrieved.ai_response_raw == 'Python is a programming language.'
    assert retrieved.processing_duration_ms == 1500


def test_get_recent_with_limit(repo):
    """Test get_recent with limit parameter."""
    now = datetime(2025, 1, 1, 12, 0, 0)
    
    # Create 10 transactions
    for i in range(10):
        transaction = Transaction(
            id=str(uuid.uuid4()),
            created_at=now + timedelta(seconds=i),
            updated_at=now + timedelta(seconds=i),
            status='pending',
            trigger_source='twitch_chat',
            trigger_user=f'user_{i}',
            trigger_message=f'Message {i}',
            trigger_timestamp=now + timedelta(seconds=i),
        )
        repo.create(transaction)
    
    # Get recent with limit
    recent = repo.get_recent(limit=5)
    
    # Verify limit is respected
    assert len(recent) == 5
    
    # Verify ordering (most recent first)
    for i in range(len(recent) - 1):
        assert recent[i].created_at >= recent[i + 1].created_at


def test_get_recent_ordering(repo):
    """Test that get_recent returns transactions in chronological order (newest first)."""
    now = datetime(2025, 1, 1, 12, 0, 0)
    
    # Create transactions with different timestamps
    timestamps = [
        now,
        now + timedelta(hours=1),
        now + timedelta(hours=2),
        now + timedelta(minutes=30),
    ]
    
    for i, ts in enumerate(timestamps):
        transaction = Transaction(
            id=str(uuid.uuid4()),
            created_at=ts,
            updated_at=ts,
            status='pending',
            trigger_source='twitch_chat',
            trigger_user=f'user_{i}',
            trigger_message=f'Message {i}',
            trigger_timestamp=ts,
        )
        repo.create(transaction)
    
    # Get all recent transactions
    recent = repo.get_recent(limit=10)
    
    # Verify they are ordered newest first
    assert len(recent) == 4
    assert recent[0].created_at == now + timedelta(hours=2)
    assert recent[1].created_at == now + timedelta(hours=1)
    assert recent[2].created_at == now + timedelta(minutes=30)
    assert recent[3].created_at == now


def test_search_by_text(repo):
    """Test search with text filter."""
    now = datetime(2025, 1, 1, 12, 0, 0)
    
    # Create transactions with different messages
    messages = [
        'What is Python?',
        'Tell me about JavaScript',
        'Explain Python programming',
        'How does React work?'
    ]
    
    for i, msg in enumerate(messages):
        transaction = Transaction(
            id=str(uuid.uuid4()),
            created_at=now + timedelta(seconds=i),
            updated_at=now + timedelta(seconds=i),
            status='pending',
            trigger_source='twitch_chat',
            trigger_user=f'user_{i}',
            trigger_message=msg,
            trigger_timestamp=now + timedelta(seconds=i),
        )
        repo.create(transaction)
    
    # Search for "Python"
    results = repo.search({'text': 'Python'})
    
    # Verify results
    assert len(results) == 2
    assert all('Python' in t.trigger_message for t in results)


def test_search_by_trigger_source(repo):
    """Test search with trigger_source filter."""
    now = datetime(2025, 1, 1, 12, 0, 0)
    
    # Create transactions with different sources
    sources = ['twitch_chat', 'discord', 'twitch_chat', 'manual']
    
    for i, source in enumerate(sources):
        transaction = Transaction(
            id=str(uuid.uuid4()),
            created_at=now + timedelta(seconds=i),
            updated_at=now + timedelta(seconds=i),
            status='pending',
            trigger_source=source,
            trigger_user=f'user_{i}',
            trigger_message=f'Message {i}',
            trigger_timestamp=now + timedelta(seconds=i),
        )
        repo.create(transaction)
    
    # Search for twitch_chat
    results = repo.search({'trigger_source': 'twitch_chat'})
    
    # Verify results
    assert len(results) == 2
    assert all(t.trigger_source == 'twitch_chat' for t in results)


def test_search_by_status(repo):
    """Test search with status filter."""
    now = datetime(2025, 1, 1, 12, 0, 0)
    
    # Create transactions with different statuses
    statuses = ['pending', 'completed', 'pending', 'failed']
    
    for i, status in enumerate(statuses):
        transaction = Transaction(
            id=str(uuid.uuid4()),
            created_at=now + timedelta(seconds=i),
            updated_at=now + timedelta(seconds=i),
            status=status,
            trigger_source='twitch_chat',
            trigger_user=f'user_{i}',
            trigger_message=f'Message {i}',
            trigger_timestamp=now + timedelta(seconds=i),
        )
        repo.create(transaction)
    
    # Search for completed
    results = repo.search({'status': 'completed'})
    
    # Verify results
    assert len(results) == 1
    assert results[0].status == 'completed'


def test_search_by_date_range(repo):
    """Test search with date range filters."""
    base_time = datetime(2025, 1, 1, 12, 0, 0)
    
    # Create transactions across different times
    for i in range(5):
        transaction = Transaction(
            id=str(uuid.uuid4()),
            created_at=base_time + timedelta(hours=i),
            updated_at=base_time + timedelta(hours=i),
            status='pending',
            trigger_source='twitch_chat',
            trigger_user=f'user_{i}',
            trigger_message=f'Message {i}',
            trigger_timestamp=base_time + timedelta(hours=i),
        )
        repo.create(transaction)
    
    # Search for transactions in a specific range
    start_date = base_time + timedelta(hours=1)
    end_date = base_time + timedelta(hours=3)
    
    results = repo.search({
        'start_date': start_date,
        'end_date': end_date
    })
    
    # Verify results (should include hours 1, 2, 3)
    assert len(results) == 3
    for t in results:
        assert start_date <= t.created_at <= end_date


def test_search_combined_filters(repo):
    """Test search with multiple filters combined."""
    now = datetime(2025, 1, 1, 12, 0, 0)
    
    # Create diverse transactions
    transactions_data = [
        ('twitch_chat', 'user1', 'Python question', 'completed'),
        ('discord', 'user2', 'JavaScript question', 'completed'),
        ('twitch_chat', 'user3', 'Python help', 'pending'),
        ('twitch_chat', 'user4', 'React question', 'completed'),
    ]
    
    for i, (source, user, message, status) in enumerate(transactions_data):
        transaction = Transaction(
            id=str(uuid.uuid4()),
            created_at=now + timedelta(seconds=i),
            updated_at=now + timedelta(seconds=i),
            status=status,
            trigger_source=source,
            trigger_user=user,
            trigger_message=message,
            trigger_timestamp=now + timedelta(seconds=i),
        )
        repo.create(transaction)
    
    # Search for twitch_chat + completed + Python
    results = repo.search({
        'trigger_source': 'twitch_chat',
        'status': 'completed',
        'text': 'Python'
    })
    
    # Should only match the first transaction
    assert len(results) == 1
    assert results[0].trigger_user == 'user1'


def test_count(repo):
    """Test counting total transactions."""
    now = datetime(2025, 1, 1, 12, 0, 0)
    
    # Initially should be 0
    assert repo.count() == 0
    
    # Create 5 transactions
    for i in range(5):
        transaction = Transaction(
            id=str(uuid.uuid4()),
            created_at=now + timedelta(seconds=i),
            updated_at=now + timedelta(seconds=i),
            status='pending',
            trigger_source='twitch_chat',
            trigger_user=f'user_{i}',
            trigger_message=f'Message {i}',
            trigger_timestamp=now + timedelta(seconds=i),
        )
        repo.create(transaction)
    
    # Should now be 5
    assert repo.count() == 5


def test_archive_old(repo):
    """Test archival of old transactions."""
    now = datetime(2025, 1, 1, 12, 0, 0)
    
    # Create 15 transactions
    for i in range(15):
        transaction = Transaction(
            id=str(uuid.uuid4()),
            created_at=now + timedelta(seconds=i),
            updated_at=now + timedelta(seconds=i),
            status='pending',
            trigger_source='twitch_chat',
            trigger_user=f'user_{i}',
            trigger_message=f'Message {i}',
            trigger_timestamp=now + timedelta(seconds=i),
        )
        repo.create(transaction)
    
    # Archive to keep only 10
    archived_count = repo.archive_old(keep_count=10)
    
    # Verify 5 were archived
    assert archived_count == 5
    
    # Verify only 10 remain
    assert repo.count() == 10
    
    # Verify the most recent 10 are kept
    recent = repo.get_recent(limit=10)
    assert len(recent) == 10
    # The oldest kept should be from second 5 (0-indexed)
    assert recent[-1].trigger_user == 'user_5'


def test_archive_old_when_below_threshold(repo):
    """Test that archival does nothing when below threshold."""
    now = datetime(2025, 1, 1, 12, 0, 0)
    
    # Create only 5 transactions
    for i in range(5):
        transaction = Transaction(
            id=str(uuid.uuid4()),
            created_at=now + timedelta(seconds=i),
            updated_at=now + timedelta(seconds=i),
            status='pending',
            trigger_source='twitch_chat',
            trigger_user=f'user_{i}',
            trigger_message=f'Message {i}',
            trigger_timestamp=now + timedelta(seconds=i),
        )
        repo.create(transaction)
    
    # Try to archive with keep_count=10
    archived_count = repo.archive_old(keep_count=10)
    
    # Nothing should be archived
    assert archived_count == 0
    assert repo.count() == 5


def test_archive_with_more_than_10000_transactions(repo):
    """
    Test archival with > 10,000 transactions.
    Validates: Requirements 13.4
    """
    now = datetime(2025, 1, 1, 12, 0, 0)
    
    # Create 10,500 transactions (more than the 10,000 threshold)
    transaction_count = 10500
    for i in range(transaction_count):
        transaction = Transaction(
            id=f'txn_{i:06d}',
            created_at=now + timedelta(seconds=i),
            updated_at=now + timedelta(seconds=i),
            status='completed',
            trigger_source='twitch_chat',
            trigger_user=f'user_{i % 100}',  # Cycle through 100 users
            trigger_message=f'Message {i}',
            trigger_timestamp=now + timedelta(seconds=i),
        )
        repo.create(transaction)
    
    # Verify we have all transactions
    assert repo.count() == transaction_count
    
    # Archive to keep only 10,000
    archived_count = repo.archive_old(keep_count=10000)
    
    # Verify 500 were archived
    assert archived_count == 500
    
    # Verify exactly 10,000 remain
    assert repo.count() == 10000
    
    # Verify the most recent 10,000 are kept
    recent = repo.get_recent(limit=10000)
    assert len(recent) == 10000
    
    # The newest should be the last created (index 10499)
    assert recent[0].id == 'txn_010499'
    
    # The oldest kept should be at index 500 (10500 - 10000 = 500)
    assert recent[-1].id == 'txn_000500'


def test_archive_preserves_most_recent_transactions(repo):
    """
    Test that archival preserves the most recent transactions.
    Validates: Requirements 13.4
    """
    now = datetime(2025, 1, 1, 12, 0, 0)
    
    # Create 100 transactions with specific IDs and timestamps
    for i in range(100):
        transaction = Transaction(
            id=f'txn_{i:03d}',
            created_at=now + timedelta(minutes=i),
            updated_at=now + timedelta(minutes=i),
            status='completed',
            trigger_source='twitch_chat',
            trigger_user=f'user_{i}',
            trigger_message=f'Message {i}',
            trigger_timestamp=now + timedelta(minutes=i),
        )
        repo.create(transaction)
    
    # Archive to keep only 30
    archived_count = repo.archive_old(keep_count=30)
    
    # Verify 70 were archived
    assert archived_count == 70
    
    # Get all remaining transactions
    remaining = repo.get_recent(limit=100)
    
    # Should have exactly 30
    assert len(remaining) == 30
    
    # Verify they are the most recent (IDs 70-99)
    remaining_ids = [t.id for t in remaining]
    expected_ids = [f'txn_{i:03d}' for i in range(70, 100)]
    
    # Sort both for comparison (remaining is already sorted newest first)
    assert sorted(remaining_ids) == sorted(expected_ids)
    
    # Verify the oldest transactions (0-69) are gone
    for i in range(70):
        old_transaction = repo.get_by_id(f'txn_{i:03d}')
        assert old_transaction is None, f"Transaction txn_{i:03d} should have been archived"


def test_archived_data_integrity(repo):
    """
    Test that archived transactions maintain data integrity.
    Validates: Requirements 13.4
    """
    now = datetime(2025, 1, 1, 12, 0, 0)
    
    # Create transactions with complete data
    for i in range(50):
        transaction = Transaction(
            id=f'txn_{i:03d}',
            created_at=now + timedelta(seconds=i),
            updated_at=now + timedelta(seconds=i),
            status='completed',
            trigger_source='twitch_chat',
            trigger_user=f'user_{i}',
            trigger_message=f'Message {i}',
            trigger_timestamp=now + timedelta(seconds=i),
            trigger_metadata={'test': f'metadata_{i}'},
            system_prompt='Test system prompt',
            user_input=f'Input {i}',
            final_prompt=f'Final prompt {i}',
            prompt_assembled_at=now + timedelta(seconds=i, milliseconds=100),
            ai_response_raw=f'Response {i}',
            ai_model='test_model',
            ai_response_received_at=now + timedelta(seconds=i, milliseconds=200),
            outbound_message=f'Outbound {i}',
            outbound_destination='twitch',
            outbound_sent_at=now + timedelta(seconds=i, milliseconds=300),
            outbound_confirmed=True,
            processing_duration_ms=300,
            stage_durations={'prompt': 100, 'ai': 100, 'outbound': 100}
        )
        repo.create(transaction)
    
    # Store the data of transactions that should be kept (30-49)
    transactions_to_keep = []
    for i in range(30, 50):
        t = repo.get_by_id(f'txn_{i:03d}')
        transactions_to_keep.append(t)
    
    # Archive to keep only 20
    archived_count = repo.archive_old(keep_count=20)
    
    # Verify 30 were archived
    assert archived_count == 30
    
    # Verify the kept transactions maintain all their data
    for original_transaction in transactions_to_keep:
        retrieved = repo.get_by_id(original_transaction.id)
        
        # Verify all fields are preserved
        assert retrieved is not None
        assert retrieved.id == original_transaction.id
        assert retrieved.trigger_user == original_transaction.trigger_user
        assert retrieved.trigger_message == original_transaction.trigger_message
        assert retrieved.trigger_metadata == original_transaction.trigger_metadata
        assert retrieved.system_prompt == original_transaction.system_prompt
        assert retrieved.user_input == original_transaction.user_input
        assert retrieved.final_prompt == original_transaction.final_prompt
        assert retrieved.ai_response_raw == original_transaction.ai_response_raw
        assert retrieved.ai_model == original_transaction.ai_model
        assert retrieved.outbound_message == original_transaction.outbound_message
        assert retrieved.outbound_destination == original_transaction.outbound_destination
        assert retrieved.outbound_confirmed == original_transaction.outbound_confirmed
        assert retrieved.processing_duration_ms == original_transaction.processing_duration_ms
        assert retrieved.stage_durations == original_transaction.stage_durations


def test_archive_at_exact_threshold(repo):
    """Test that archival does nothing when count equals keep_count."""
    now = datetime(2025, 1, 1, 12, 0, 0)
    
    # Create exactly 10 transactions
    for i in range(10):
        transaction = Transaction(
            id=str(uuid.uuid4()),
            created_at=now + timedelta(seconds=i),
            updated_at=now + timedelta(seconds=i),
            status='pending',
            trigger_source='twitch_chat',
            trigger_user=f'user_{i}',
            trigger_message=f'Message {i}',
            trigger_timestamp=now + timedelta(seconds=i),
        )
        repo.create(transaction)
    
    # Archive with keep_count=10 (exact match)
    archived_count = repo.archive_old(keep_count=10)
    
    # Nothing should be archived
    assert archived_count == 0
    assert repo.count() == 10
