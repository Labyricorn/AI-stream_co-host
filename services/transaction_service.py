"""
Transaction service for orchestrating the AI interaction pipeline.
Manages the complete lifecycle of transactions from trigger to response.
"""
import uuid
import re
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any
from config import Config
from models.transaction import Transaction
from repositories.transaction_repository import TransactionRepository
from services.prompt_service import PromptService
from clients.ollama_client import OllamaClient
from clients.streamerbot_client import StreamerbotClient

logger = logging.getLogger(__name__)


class TransactionService:
    """
    Service for managing transaction lifecycle and orchestrating the AI pipeline.
    
    Coordinates between prompt assembly, AI generation, and message delivery
    while tracking each stage for observability.
    """
    
    def __init__(self, 
                 repository: Optional[TransactionRepository] = None,
                 prompt_service: Optional[PromptService] = None,
                 ollama_client: Optional[OllamaClient] = None,
                 streamerbot_client: Optional[StreamerbotClient] = None,
                 socket_server: Optional[Any] = None):
        """
        Initialize transaction service with dependencies.
        
        Args:
            repository: Transaction repository (creates default if None)
            prompt_service: Prompt assembly service (creates default if None)
            ollama_client: Ollama API client (creates default if None)
            streamerbot_client: Streamer.bot client (creates default if None)
            socket_server: WebSocket server for real-time updates (optional)
        """
        self.repository = repository or TransactionRepository(Config.DATABASE_PATH)
        self.prompt_service = prompt_service or PromptService()
        self.ollama_client = ollama_client or OllamaClient()
        self.streamerbot_client = streamerbot_client or StreamerbotClient()
        self.socket_server = socket_server
        self.command_prefix = Config.COMMAND_PREFIX
    
    def create_transaction(self, trigger_data: Dict[str, Any]) -> Transaction:
        """
        Create new transaction from inbound trigger.
        
        Args:
            trigger_data: Dictionary containing trigger information:
                - source: Trigger source (e.g., 'twitch_chat', 'manual')
                - user: Username (optional)
                - message: Complete message text
                - timestamp: Trigger timestamp (optional, uses now if not provided)
                - metadata: Additional metadata (optional)
        
        Returns:
            Created Transaction object
            
        Raises:
            ValueError: If required fields are missing or invalid
            Exception: For database or other errors
        """
        try:
            logger.info(f"Creating transaction from {trigger_data.get('source', 'unknown')} source")
            
            now = datetime.now()
            
            # Parse timestamp if provided, otherwise use current time
            trigger_timestamp = trigger_data.get('timestamp')
            if isinstance(trigger_timestamp, str):
                try:
                    trigger_timestamp = datetime.fromisoformat(trigger_timestamp.replace('Z', '+00:00'))
                except ValueError as e:
                    logger.warning(f"Invalid timestamp format: {trigger_timestamp}, using current time. Error: {e}")
                    trigger_timestamp = now
            elif not isinstance(trigger_timestamp, datetime):
                trigger_timestamp = now
            
            transaction = Transaction(
                id=str(uuid.uuid4()),
                created_at=now,
                updated_at=now,
                status='pending',
                trigger_source=trigger_data.get('source', 'unknown'),
                trigger_user=trigger_data.get('user'),
                trigger_message=trigger_data['message'],
                trigger_timestamp=trigger_timestamp,
                trigger_metadata=trigger_data.get('metadata', {})
            )
            
            # Persist to database
            self.repository.create(transaction)
            logger.info(f"Transaction {transaction.id} created successfully")
            
            # Emit transaction_created event via WebSocket
            try:
                if self.socket_server:
                    self.socket_server.emit_transaction_created(transaction.to_dict())
            except Exception as e:
                logger.error(f"Failed to emit transaction_created event: {e}", exc_info=True)
                # Don't fail transaction creation if WebSocket broadcast fails
            
            return transaction
            
        except KeyError as e:
            logger.error(f"Missing required field in trigger_data: {e}", exc_info=True)
            raise ValueError(f"Missing required field: {e}")
        except Exception as e:
            logger.error(f"Failed to create transaction: {e}", exc_info=True)
            raise
    
    def _emit_transaction_update(self, transaction_id: str) -> None:
        """
        Emit transaction update via WebSocket.
        
        Args:
            transaction_id: ID of transaction to broadcast
        """
        try:
            if self.socket_server:
                transaction = self.repository.get_by_id(transaction_id)
                if transaction:
                    self.socket_server.emit_transaction_updated(transaction.to_dict())
        except Exception as e:
            logger.error(f"Failed to emit transaction update for {transaction_id}: {e}", exc_info=True)
            # Don't fail the transaction if WebSocket broadcast fails
    
    def _parse_command(self, message: str) -> Optional[Dict[str, str]]:
        """
        Parse command from message and extract user input.
        
        Args:
            message: Complete message text
        
        Returns:
            Dictionary with 'command' and 'query' keys if valid command,
            None if not a valid command
        """
        message = message.strip()
        
        # Check if message starts with command prefix
        if not message.startswith(self.command_prefix):
            return None
        
        # Extract command and query
        # Pattern: !askbot <query text> (DOTALL flag allows . to match newlines)
        pattern = rf'^{re.escape(self.command_prefix)}\s+(.+)$'
        match = re.match(pattern, message, re.IGNORECASE | re.DOTALL)
        
        if match:
            query = match.group(1).strip()
            return {
                'command': self.command_prefix,
                'query': query
            }
        
        # Command without query text
        if message.strip() == self.command_prefix:
            return None
        
        return None
    
    def process_transaction(self, transaction_id: str) -> None:
        """
        Execute full pipeline for a transaction.
        
        Pipeline stages:
        1. Parse command and extract user input
        2. Assemble prompt using PromptService
        3. Call Ollama via OllamaClient
        4. Format response using StreamerbotClient
        5. Send to Streamer.bot
        6. Update transaction at each stage
        
        Args:
            transaction_id: ID of transaction to process
        
        Raises:
            ValueError: If transaction not found or invalid
            Exception: For errors during pipeline execution (captured in transaction)
        """
        logger.info(f"Starting transaction processing for {transaction_id}")
        
        transaction = self.repository.get_by_id(transaction_id)
        if not transaction:
            logger.error(f"Transaction {transaction_id} not found")
            raise ValueError(f"Transaction {transaction_id} not found")
        
        stage_start_times = {}
        stage_durations = {}
        
        try:
            # Update status to processing
            logger.debug(f"Transaction {transaction_id}: Updating status to processing")
            self.repository.update(transaction_id, {'status': 'processing'})
            
            # Stage 1: Parse command and extract user input
            logger.debug(f"Transaction {transaction_id}: Stage 1 - Parsing command")
            stage_start_times['parse'] = datetime.now()
            parsed = self._parse_command(transaction.trigger_message)
            
            if not parsed:
                # Invalid command - mark as failed
                logger.warning(f"Transaction {transaction_id}: Invalid command format or empty query")
                self.repository.update(transaction_id, {
                    'status': 'failed',
                    'ai_error': 'Invalid command format or empty query'
                })
                # Emit transaction_failed event
                try:
                    if self.socket_server:
                        transaction = self.repository.get_by_id(transaction_id)
                        if transaction:
                            self.socket_server.emit_transaction_failed(transaction.to_dict())
                except Exception as e:
                    logger.error(f"Failed to emit transaction_failed event: {e}", exc_info=True)
                return
            
            user_query = parsed['query']
            stage_durations['parse'] = int((datetime.now() - stage_start_times['parse']).total_seconds() * 1000)
            logger.info(f"Transaction {transaction_id}: Command parsed successfully (took {stage_durations['parse']}ms)")
            
            # Stage 2: Assemble prompt (with context integration)
            logger.debug(f"Transaction {transaction_id}: Stage 2 - Assembling prompt")
            stage_start_times['prompt'] = datetime.now()
            try:
                # Assemble prompt with context integration
                prompt_data = self.prompt_service.assemble_prompt(
                    user_query, 
                    include_context=True,
                    transaction_id=transaction_id
                )
                prompt_assembled_at = datetime.now()
                stage_durations['prompt'] = int((prompt_assembled_at - stage_start_times['prompt']).total_seconds() * 1000)
                
                # Prepare update data
                update_data = {
                    'system_prompt': prompt_data['system_prompt'],
                    'user_input': prompt_data['user_input'],
                    'final_prompt': prompt_data['final_prompt'],
                    'prompt_assembled_at': prompt_assembled_at,
                    'stage_durations': stage_durations
                }
                
                # Add context fields if context was included
                if prompt_data.get('context_included'):
                    update_data['context_snapshot_id'] = prompt_data.get('snapshot_id')
                    update_data['context_included'] = True
                    logger.debug(f"Transaction {transaction_id}: Context included with snapshot {prompt_data.get('snapshot_id')}")
                
                self.repository.update(transaction_id, update_data)
                
                logger.info(f"Transaction {transaction_id}: Prompt assembled successfully (took {stage_durations['prompt']}ms)")
                
                # Emit transaction_updated event after prompt assembly
                self._emit_transaction_update(transaction_id)
                
                # Emit context flash event if context was used
                if prompt_data.get('context_included') and self.prompt_service.context_service:
                    try:
                        self.prompt_service.context_service.emit_context_flash(
                            transaction_id, 
                            prompt_data.get('snapshot_id')
                        )
                    except Exception as flash_error:
                        logger.warning(f"Failed to emit context flash: {flash_error}")
                
            except Exception as e:
                logger.error(f"Transaction {transaction_id}: Prompt assembly failed: {e}", exc_info=True)
                raise
            
            # Stage 3: Call Ollama
            logger.debug(f"Transaction {transaction_id}: Stage 3 - Calling Ollama API")
            stage_start_times['ollama'] = datetime.now()
            try:
                ollama_response = self.ollama_client.generate(prompt_data['final_prompt'])
                ai_response_received_at = datetime.now()
                stage_durations['ollama'] = int((ai_response_received_at - stage_start_times['ollama']).total_seconds() * 1000)
                
                logger.info(f"Transaction {transaction_id}: Ollama response received (took {stage_durations['ollama']}ms)")
                
                self.repository.update(transaction_id, {
                    'ai_response_raw': ollama_response['response'],
                    'ai_model': ollama_response.get('model', Config.OLLAMA_MODEL),
                    'ai_response_received_at': ai_response_received_at,
                    'stage_durations': stage_durations
                })
                
                # Emit transaction_updated event after AI response
                self._emit_transaction_update(transaction_id)
                
            except Exception as e:
                # Ollama error - capture and fail transaction
                logger.error(f"Transaction {transaction_id}: Ollama API call failed: {e}", exc_info=True)
                stage_durations['ollama'] = int((datetime.now() - stage_start_times['ollama']).total_seconds() * 1000)
                error_message = f"Ollama API error: {str(e)}"
                self.repository.update(transaction_id, {
                    'status': 'failed',
                    'ai_error': error_message,
                    'stage_durations': stage_durations
                })
                
                # Emit transaction_failed event
                try:
                    if self.socket_server:
                        transaction = self.repository.get_by_id(transaction_id)
                        if transaction:
                            self.socket_server.emit_transaction_failed(transaction.to_dict())
                except Exception as emit_error:
                    logger.error(f"Failed to emit transaction_failed event: {emit_error}", exc_info=True)
                return
            
            # Stage 4: Format response
            logger.debug(f"Transaction {transaction_id}: Stage 4 - Formatting response")
            stage_start_times['format'] = datetime.now()
            try:
                formatted_message = self.streamerbot_client.format_message(ollama_response['response'])
                stage_durations['format'] = int((datetime.now() - stage_start_times['format']).total_seconds() * 1000)
                
                logger.info(f"Transaction {transaction_id}: Response formatted (took {stage_durations['format']}ms)")
                
                self.repository.update(transaction_id, {
                    'outbound_message': formatted_message,
                    'outbound_destination': 'twitch_chat',
                    'stage_durations': stage_durations
                })
                
                # Emit transaction_updated event after formatting
                self._emit_transaction_update(transaction_id)
            except Exception as e:
                logger.error(f"Transaction {transaction_id}: Message formatting failed: {e}", exc_info=True)
                raise
            
            # Stage 5: Send to Streamer.bot
            logger.debug(f"Transaction {transaction_id}: Stage 5 - Sending to Streamer.bot")
            stage_start_times['send'] = datetime.now()
            try:
                delivery_confirmed = self.streamerbot_client.send_message(formatted_message)
                outbound_sent_at = datetime.now()
                stage_durations['send'] = int((outbound_sent_at - stage_start_times['send']).total_seconds() * 1000)
                
                # Calculate total processing duration
                processing_duration_ms = int((outbound_sent_at - transaction.created_at).total_seconds() * 1000)
                
                logger.info(f"Transaction {transaction_id}: Message sent to Streamer.bot (took {stage_durations['send']}ms, total: {processing_duration_ms}ms)")
                
                self.repository.update(transaction_id, {
                    'status': 'completed',
                    'outbound_sent_at': outbound_sent_at,
                    'outbound_confirmed': delivery_confirmed,
                    'processing_duration_ms': processing_duration_ms,
                    'stage_durations': stage_durations
                })
                
                # Emit transaction_completed event
                try:
                    if self.socket_server:
                        transaction = self.repository.get_by_id(transaction_id)
                        if transaction:
                            self.socket_server.emit_transaction_completed(transaction.to_dict())
                except Exception as emit_error:
                    logger.error(f"Failed to emit transaction_completed event: {emit_error}", exc_info=True)
                
                logger.info(f"Transaction {transaction_id}: Processing completed successfully")
                
            except Exception as e:
                # Streamer.bot error - capture and fail transaction
                logger.error(f"Transaction {transaction_id}: Streamer.bot delivery failed: {e}", exc_info=True)
                stage_durations['send'] = int((datetime.now() - stage_start_times['send']).total_seconds() * 1000)
                processing_duration_ms = int((datetime.now() - transaction.created_at).total_seconds() * 1000)
                error_message = f"Streamer.bot delivery error: {str(e)}"
                
                self.repository.update(transaction_id, {
                    'status': 'failed',
                    'outbound_error': error_message,
                    'processing_duration_ms': processing_duration_ms,
                    'stage_durations': stage_durations
                })
                
                # Emit transaction_failed event
                try:
                    if self.socket_server:
                        transaction = self.repository.get_by_id(transaction_id)
                        if transaction:
                            self.socket_server.emit_transaction_failed(transaction.to_dict())
                except Exception as emit_error:
                    logger.error(f"Failed to emit transaction_failed event: {emit_error}", exc_info=True)
                return
        
        except Exception as e:
            # Unexpected error - capture and fail transaction
            logger.error(f"Transaction {transaction_id}: Unexpected error during processing: {e}", exc_info=True)
            processing_duration_ms = int((datetime.now() - transaction.created_at).total_seconds() * 1000)
            error_message = f"Unexpected error: {str(e)}"
            
            try:
                self.repository.update(transaction_id, {
                    'status': 'failed',
                    'ai_error': error_message,
                    'processing_duration_ms': processing_duration_ms,
                    'stage_durations': stage_durations
                })
            except Exception as update_error:
                logger.error(f"Failed to update transaction {transaction_id} with error state: {update_error}", exc_info=True)
            
            # Emit transaction_failed event
            try:
                if self.socket_server:
                    transaction = self.repository.get_by_id(transaction_id)
                    if transaction:
                        self.socket_server.emit_transaction_failed(transaction.to_dict())
            except Exception as emit_error:
                logger.error(f"Failed to emit transaction_failed event: {emit_error}", exc_info=True)
            raise
    
    def get_transaction(self, transaction_id: str) -> Optional[Transaction]:
        """
        Retrieve transaction by ID.
        
        Args:
            transaction_id: ID of transaction to retrieve
        
        Returns:
            Transaction object or None if not found
        """
        try:
            logger.debug(f"Retrieving transaction {transaction_id}")
            return self.repository.get_by_id(transaction_id)
        except Exception as e:
            logger.error(f"Failed to retrieve transaction {transaction_id}: {e}", exc_info=True)
            raise
    
    def get_recent_transactions(self, limit: int = 50) -> List[Transaction]:
        """
        Get most recent transactions.
        
        Args:
            limit: Maximum number of transactions to return (default: 50)
        
        Returns:
            List of Transaction objects ordered by created_at DESC
        """
        try:
            logger.debug(f"Retrieving {limit} recent transactions")
            transactions = self.repository.get_recent(limit)
            logger.debug(f"Retrieved {len(transactions)} transactions")
            return transactions
        except Exception as e:
            logger.error(f"Failed to retrieve recent transactions: {e}", exc_info=True)
            raise
    
    def search_transactions(self, filters: Dict[str, Any]) -> List[Transaction]:
        """
        Search transactions with filters.
        
        Supported filters:
        - text: Search across all text fields
        - trigger_source: Filter by trigger source
        - trigger_user: Filter by trigger user
        - status: Filter by status
        - start_date: Filter by created_at >= start_date
        - end_date: Filter by created_at <= end_date
        - limit: Maximum number of results
        
        Args:
            filters: Dictionary of filter criteria
        
        Returns:
            List of matching Transaction objects
        """
        try:
            logger.debug(f"Searching transactions with filters: {filters}")
            transactions = self.repository.search(filters)
            logger.debug(f"Search returned {len(transactions)} transactions")
            return transactions
        except Exception as e:
            logger.error(f"Failed to search transactions: {e}", exc_info=True)
            raise
