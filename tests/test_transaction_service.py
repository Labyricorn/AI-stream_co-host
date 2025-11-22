"""
Unit tests for TransactionService.
Tests transaction creation, command parsing, pipeline execution, and error handling.
"""
import pytest
import tempfile
import os
from unittest.mock import Mock, patch
from datetime import datetime

from services.transaction_service import TransactionService
from repositories.transaction_repository import TransactionRepository
from services.prompt_service import PromptService
from clients.ollama_client import OllamaClient
from clients.streamerbot_client import StreamerbotClient
from config import Config


class TestTransactionService:
    """Unit tests for TransactionService."""
    
    def setup_method(self):
        """Set up test fixtures."""
        # Create temporary database
        self.tmp_file = tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.db')
        self.db_path = self.tmp_file.name
        self.tmp_file.close()
        
        # Create test repository
        self.repository = TransactionRepository(self.db_path)
        self.prompt_service = PromptService()
        self.ollama_client = Mock(spec=OllamaClient)
        self.streamerbot_client = Mock(spec=StreamerbotClient)
        
        # Create service
        self.service = TransactionService(
            repository=self.repository,
            prompt_service=self.prompt_service,
            ollama_client=self.ollama_client,
            streamerbot_client=self.streamerbot_client
        )
    
    def teardown_method(self):
        """Clean up test fixtures."""
        if os.path.exists(self.db_path):
            os.unlink(self.db_path)
    
    def test_create_transaction(self):
        """Test transaction creation with valid trigger data."""
        trigger_data = {
            'source': 'twitch_chat',
            'user': 'test_user',
            'message': '!askbot What is Python?',
            'timestamp': datetime.now(),
            'metadata': {'platform': 'twitch'}
        }
        
        transaction = self.service.create_transaction(trigger_data)
        
        # Verify transaction was created
        assert transaction is not None
        assert transaction.id is not None
        assert transaction.status == 'pending'
        assert transaction.trigger_source == 'twitch_chat'
        assert transaction.trigger_user == 'test_user'
        assert transaction.trigger_message == '!askbot What is Python?'
        assert transaction.trigger_metadata == {'platform': 'twitch'}
        
        # Verify transaction was persisted
        retrieved = self.repository.get_by_id(transaction.id)
        assert retrieved is not None
        assert retrieved.id == transaction.id
    
    def test_create_transaction_with_string_timestamp(self):
        """Test transaction creation with ISO format timestamp string."""
        trigger_data = {
            'source': 'manual',
            'message': '!askbot test',
            'timestamp': '2025-11-20T10:30:00Z'
        }
        
        transaction = self.service.create_transaction(trigger_data)
        
        assert transaction is not None
        assert isinstance(transaction.trigger_timestamp, datetime)
    
    def test_create_transaction_defaults(self):
        """Test transaction creation with minimal data uses defaults."""
        trigger_data = {
            'message': '!askbot test'
        }
        
        transaction = self.service.create_transaction(trigger_data)
        
        assert transaction is not None
        assert transaction.trigger_source == 'unknown'
        assert transaction.trigger_user is None
        assert isinstance(transaction.trigger_timestamp, datetime)
        assert transaction.trigger_metadata == {}
    
    def test_parse_command_valid(self):
        """Test command parsing with valid command."""
        message = "!askbot What is the meaning of life?"
        
        parsed = self.service._parse_command(message)
        
        assert parsed is not None
        assert parsed['command'] == '!askbot'
        assert parsed['query'] == 'What is the meaning of life?'
    
    def test_parse_command_with_extra_whitespace(self):
        """Test command parsing handles extra whitespace."""
        message = "!askbot    What is Python?   "
        
        parsed = self.service._parse_command(message)
        
        assert parsed is not None
        assert parsed['query'] == 'What is Python?'
    
    def test_parse_command_with_newlines(self):
        """Test command parsing handles multiline queries."""
        message = "!askbot What is Python?\nAnd why is it popular?"
        
        parsed = self.service._parse_command(message)
        
        assert parsed is not None
        assert 'What is Python?' in parsed['query']
        assert 'And why is it popular?' in parsed['query']
    
    def test_parse_command_no_prefix(self):
        """Test command parsing rejects messages without prefix."""
        message = "What is Python?"
        
        parsed = self.service._parse_command(message)
        
        assert parsed is None
    
    def test_parse_command_wrong_prefix(self):
        """Test command parsing rejects wrong command prefix."""
        message = "!wrongbot What is Python?"
        
        parsed = self.service._parse_command(message)
        
        assert parsed is None
    
    def test_parse_command_no_query(self):
        """Test command parsing rejects command without query."""
        message = "!askbot"
        
        parsed = self.service._parse_command(message)
        
        assert parsed is None
    
    def test_parse_command_only_whitespace_query(self):
        """Test command parsing rejects command with only whitespace."""
        message = "!askbot    "
        
        parsed = self.service._parse_command(message)
        
        # Should parse but query will be empty after strip
        # The process_transaction will handle this as invalid
        assert parsed is None or parsed['query'] == ''
    
    def test_process_transaction_success(self):
        """Test full pipeline execution with successful completion."""
        # Set up mocks
        self.ollama_client.generate.return_value = {
            'response': 'Python is a programming language.',
            'model': 'llama2',
            'done': True
        }
        self.streamerbot_client.format_message.return_value = 'Python is a programming language.'
        self.streamerbot_client.send_message.return_value = True
        
        # Create transaction
        trigger_data = {
            'source': 'twitch_chat',
            'user': 'test_user',
            'message': '!askbot What is Python?'
        }
        transaction = self.service.create_transaction(trigger_data)
        
        # Process transaction
        self.service.process_transaction(transaction.id)
        
        # Verify transaction was updated
        updated = self.repository.get_by_id(transaction.id)
        assert updated.status == 'completed'
        assert updated.user_input == 'What is Python?'
        assert updated.ai_response_raw == 'Python is a programming language.'
        assert updated.outbound_message == 'Python is a programming language.'
        assert updated.outbound_confirmed is True
        assert updated.processing_duration_ms is not None
        
        # Verify mocks were called
        self.ollama_client.generate.assert_called_once()
        self.streamerbot_client.send_message.assert_called_once()
    
    def test_process_transaction_invalid_command(self):
        """Test pipeline handles invalid command format."""
        # Create transaction with invalid command
        trigger_data = {
            'source': 'twitch_chat',
            'user': 'test_user',
            'message': '!askbot'  # No query
        }
        transaction = self.service.create_transaction(trigger_data)
        
        # Process transaction
        self.service.process_transaction(transaction.id)
        
        # Verify transaction failed
        updated = self.repository.get_by_id(transaction.id)
        assert updated.status == 'failed'
        assert 'Invalid command' in updated.ai_error
        
        # Verify Ollama was not called
        self.ollama_client.generate.assert_not_called()
    
    def test_process_transaction_ollama_error(self):
        """Test pipeline handles Ollama errors."""
        # Set up mock to raise exception
        self.ollama_client.generate.side_effect = Exception("Ollama timeout")
        
        # Create transaction
        trigger_data = {
            'source': 'twitch_chat',
            'user': 'test_user',
            'message': '!askbot What is Python?'
        }
        transaction = self.service.create_transaction(trigger_data)
        
        # Process transaction
        self.service.process_transaction(transaction.id)
        
        # Verify transaction failed
        updated = self.repository.get_by_id(transaction.id)
        assert updated.status == 'failed'
        assert updated.ai_error is not None
        assert 'Ollama timeout' in updated.ai_error
        
        # Verify prompt was assembled before failure
        assert updated.system_prompt is not None
        assert updated.user_input is not None
        
        # Verify Streamer.bot was not called
        self.streamerbot_client.send_message.assert_not_called()
    
    def test_process_transaction_streamerbot_error(self):
        """Test pipeline handles Streamer.bot errors."""
        # Set up mocks
        self.ollama_client.generate.return_value = {
            'response': 'Python is a programming language.',
            'model': 'llama2',
            'done': True
        }
        self.streamerbot_client.format_message.return_value = 'Python is a programming language.'
        self.streamerbot_client.send_message.side_effect = Exception("Webhook unavailable")
        
        # Create transaction
        trigger_data = {
            'source': 'twitch_chat',
            'user': 'test_user',
            'message': '!askbot What is Python?'
        }
        transaction = self.service.create_transaction(trigger_data)
        
        # Process transaction
        self.service.process_transaction(transaction.id)
        
        # Verify transaction failed
        updated = self.repository.get_by_id(transaction.id)
        assert updated.status == 'failed'
        assert updated.outbound_error is not None
        assert 'Webhook unavailable' in updated.outbound_error
        
        # Verify AI response was captured before failure
        assert updated.ai_response_raw is not None
    
    def test_process_transaction_not_found(self):
        """Test processing non-existent transaction raises error."""
        with pytest.raises(ValueError, match="Transaction .* not found"):
            self.service.process_transaction('non-existent-id')
    
    def test_get_transaction(self):
        """Test retrieving transaction by ID."""
        # Create transaction
        trigger_data = {
            'source': 'twitch_chat',
            'message': '!askbot test'
        }
        transaction = self.service.create_transaction(trigger_data)
        
        # Retrieve transaction
        retrieved = self.service.get_transaction(transaction.id)
        
        assert retrieved is not None
        assert retrieved.id == transaction.id
    
    def test_get_transaction_not_found(self):
        """Test retrieving non-existent transaction returns None."""
        retrieved = self.service.get_transaction('non-existent-id')
        
        assert retrieved is None
    
    def test_get_recent_transactions(self):
        """Test retrieving recent transactions."""
        # Create multiple transactions
        for i in range(5):
            trigger_data = {
                'source': 'twitch_chat',
                'message': f'!askbot test {i}'
            }
            self.service.create_transaction(trigger_data)
        
        # Retrieve recent transactions
        recent = self.service.get_recent_transactions(limit=3)
        
        assert len(recent) == 3
        # Should be in reverse chronological order
        assert 'test 4' in recent[0].trigger_message
        assert 'test 3' in recent[1].trigger_message
        assert 'test 2' in recent[2].trigger_message
    
    def test_search_transactions_by_text(self):
        """Test searching transactions by text."""
        # Create transactions
        self.service.create_transaction({
            'source': 'twitch_chat',
            'message': '!askbot What is Python?'
        })
        self.service.create_transaction({
            'source': 'twitch_chat',
            'message': '!askbot What is JavaScript?'
        })
        
        # Search for Python
        results = self.service.search_transactions({'text': 'Python'})
        
        assert len(results) == 1
        assert 'Python' in results[0].trigger_message
    
    def test_search_transactions_by_source(self):
        """Test searching transactions by trigger source."""
        # Create transactions
        self.service.create_transaction({
            'source': 'twitch_chat',
            'message': '!askbot test 1'
        })
        self.service.create_transaction({
            'source': 'manual',
            'message': '!askbot test 2'
        })
        
        # Search for twitch_chat source
        results = self.service.search_transactions({'trigger_source': 'twitch_chat'})
        
        assert len(results) == 1
        assert results[0].trigger_source == 'twitch_chat'
    
    def test_search_transactions_by_user(self):
        """Test searching transactions by trigger user."""
        # Create transactions
        self.service.create_transaction({
            'source': 'twitch_chat',
            'user': 'alice',
            'message': '!askbot test 1'
        })
        self.service.create_transaction({
            'source': 'twitch_chat',
            'user': 'bob',
            'message': '!askbot test 2'
        })
        
        # Search for alice
        results = self.service.search_transactions({'trigger_user': 'alice'})
        
        assert len(results) == 1
        assert results[0].trigger_user == 'alice'
    
    def test_search_transactions_with_limit(self):
        """Test searching transactions with result limit."""
        # Create multiple transactions
        for i in range(10):
            self.service.create_transaction({
                'source': 'twitch_chat',
                'message': f'!askbot test {i}'
            })
        
        # Search with limit
        results = self.service.search_transactions({'limit': 5})
        
        assert len(results) == 5
