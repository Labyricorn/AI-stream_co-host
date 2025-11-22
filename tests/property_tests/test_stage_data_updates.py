"""
Property-based tests for transaction stage data updates.
Tests that each pipeline stage updates transaction data correctly.
"""
import pytest
import tempfile
import os
from unittest.mock import Mock, patch
from hypothesis import given, strategies as st, settings
from datetime import datetime

from services.transaction_service import TransactionService
from repositories.transaction_repository import TransactionRepository
from services.prompt_service import PromptService
from clients.ollama_client import OllamaClient
from clients.streamerbot_client import StreamerbotClient
from config import Config


class TestStageDataUpdates:
    """Property-based tests for stage data updates."""
    
    @given(
        user_query=st.text(min_size=1, max_size=100).filter(lambda x: x.strip() != ''),
        ai_response=st.text(min_size=1, max_size=500).filter(lambda x: x.strip() != '')
    )
    @settings(max_examples=100)
    def test_stage_data_updates(self, user_query, ai_response):
        """
        **Feature: live-transaction-inspector, Property 29: Stage data updates**
        **Validates: Requirements 13.2**
        
        For any transaction progressing through the pipeline, each completed stage
        should result in the transaction record being updated with that stage's data
        before the next stage begins.
        """
        # Create temporary database for testing
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.db') as tmp_file:
            db_path = tmp_file.name
        
        try:
            # Create service with test database
            repository = TransactionRepository(db_path)
            prompt_service = PromptService()
            
            # Mock Ollama client to return test response
            ollama_client = Mock(spec=OllamaClient)
            ollama_client.generate.return_value = {
                'response': ai_response,
                'model': 'test-model',
                'done': True
            }
            
            # Mock Streamer.bot client to simulate successful delivery
            streamerbot_client = Mock(spec=StreamerbotClient)
            streamerbot_client.format_message.return_value = ai_response[:500]
            streamerbot_client.send_message.return_value = True
            
            service = TransactionService(
                repository=repository,
                prompt_service=prompt_service,
                ollama_client=ollama_client,
                streamerbot_client=streamerbot_client
            )
            
            # Create a transaction
            trigger_data = {
                'source': 'twitch_chat',
                'user': 'test_user',
                'message': f"{Config.COMMAND_PREFIX} {user_query}",
                'timestamp': datetime.now()
            }
            
            transaction = service.create_transaction(trigger_data)
            transaction_id = transaction.id
            
            # Verify initial state
            initial_transaction = repository.get_by_id(transaction_id)
            assert initial_transaction is not None
            assert initial_transaction.status == 'pending'
            assert initial_transaction.system_prompt is None
            assert initial_transaction.user_input is None
            assert initial_transaction.ai_response_raw is None
            assert initial_transaction.outbound_message is None
            
            # Process the transaction
            service.process_transaction(transaction_id)
            
            # Retrieve updated transaction
            updated_transaction = repository.get_by_id(transaction_id)
            assert updated_transaction is not None
            
            # Verify each stage updated the transaction
            
            # Stage 1: Command parsing (implicit - user_input set in stage 2)
            # Stage 2: Prompt assembly
            assert updated_transaction.system_prompt is not None, \
                "System prompt should be set after prompt assembly stage"
            assert updated_transaction.user_input is not None, \
                "User input should be set after prompt assembly stage"
            assert updated_transaction.final_prompt is not None, \
                "Final prompt should be set after prompt assembly stage"
            assert updated_transaction.prompt_assembled_at is not None, \
                "Prompt assembled timestamp should be set after prompt assembly stage"
            
            # Stage 3: AI response
            assert updated_transaction.ai_response_raw is not None, \
                "AI response should be set after Ollama stage"
            assert updated_transaction.ai_model is not None, \
                "AI model should be set after Ollama stage"
            assert updated_transaction.ai_response_received_at is not None, \
                "AI response timestamp should be set after Ollama stage"
            
            # Stage 4: Message formatting (implicit - outbound_message set in stage 5)
            # Stage 5: Outbound delivery
            assert updated_transaction.outbound_message is not None, \
                "Outbound message should be set after formatting/sending stage"
            assert updated_transaction.outbound_destination is not None, \
                "Outbound destination should be set after sending stage"
            assert updated_transaction.outbound_sent_at is not None, \
                "Outbound sent timestamp should be set after sending stage"
            assert updated_transaction.outbound_confirmed is True, \
                "Outbound confirmed should be set after successful delivery"
            
            # Verify final status
            assert updated_transaction.status == 'completed', \
                "Transaction status should be 'completed' after successful pipeline"
            
            # Verify processing duration is calculated
            assert updated_transaction.processing_duration_ms is not None, \
                "Processing duration should be calculated"
            assert updated_transaction.processing_duration_ms > 0, \
                "Processing duration should be positive"
            
            # Verify stage durations are tracked
            assert updated_transaction.stage_durations is not None, \
                "Stage durations should be tracked"
            assert len(updated_transaction.stage_durations) > 0, \
                "Stage durations should contain timing data"
            
        finally:
            # Clean up temporary database
            if os.path.exists(db_path):
                os.unlink(db_path)
    
    @given(
        user_query=st.text(min_size=1, max_size=100).filter(lambda x: x.strip() != '')
    )
    @settings(max_examples=100)
    def test_stage_data_updates_on_failure(self, user_query):
        """
        Test that stage data is updated even when pipeline fails.
        
        This ensures observability even for failed transactions.
        """
        # Create temporary database for testing
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.db') as tmp_file:
            db_path = tmp_file.name
        
        try:
            # Create service with test database
            repository = TransactionRepository(db_path)
            prompt_service = PromptService()
            
            # Mock Ollama client to raise an exception
            ollama_client = Mock(spec=OllamaClient)
            ollama_client.generate.side_effect = Exception("Ollama service unavailable")
            
            streamerbot_client = Mock(spec=StreamerbotClient)
            
            service = TransactionService(
                repository=repository,
                prompt_service=prompt_service,
                ollama_client=ollama_client,
                streamerbot_client=streamerbot_client
            )
            
            # Create a transaction
            trigger_data = {
                'source': 'twitch_chat',
                'user': 'test_user',
                'message': f"{Config.COMMAND_PREFIX} {user_query}",
                'timestamp': datetime.now()
            }
            
            transaction = service.create_transaction(trigger_data)
            transaction_id = transaction.id
            
            # Process the transaction (will fail at Ollama stage)
            service.process_transaction(transaction_id)
            
            # Retrieve updated transaction
            updated_transaction = repository.get_by_id(transaction_id)
            assert updated_transaction is not None
            
            # Verify stages before failure were updated
            assert updated_transaction.system_prompt is not None, \
                "System prompt should be set even when pipeline fails later"
            assert updated_transaction.user_input is not None, \
                "User input should be set even when pipeline fails later"
            assert updated_transaction.final_prompt is not None, \
                "Final prompt should be set even when pipeline fails later"
            
            # Verify failure is captured
            assert updated_transaction.status == 'failed', \
                "Transaction status should be 'failed' after error"
            assert updated_transaction.ai_error is not None, \
                "AI error should be captured"
            assert 'Ollama service unavailable' in updated_transaction.ai_error, \
                "Error message should contain the actual error"
            
            # Verify stage durations are still tracked
            assert updated_transaction.stage_durations is not None, \
                "Stage durations should be tracked even on failure"
            
        finally:
            # Clean up temporary database
            if os.path.exists(db_path):
                os.unlink(db_path)
