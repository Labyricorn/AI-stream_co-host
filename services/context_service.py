"""
Context Management Service for AI Short-Term Memory Widget.
Manages chat message buffer, transcript buffer, snapshots, and configuration.
"""
import logging
import uuid
from datetime import datetime
from typing import Optional, List
from threading import Lock

from models.context import (
    ChatMessage, TranscriptSegment, ContextData, 
    ContextSnapshot, ContextConfig, ClearOperationLog
)
from repositories.context_repository import ContextRepository

logger = logging.getLogger(__name__)


class ContextService:
    """
    Core service for managing the AI's working memory.
    
    Responsibilities:
    - Maintain chat message buffer with configurable size (FIFO)
    - Maintain transcript buffer with configurable character limit
    - Create and store context snapshots
    - Provide context data to prompt assembly
    - Handle context clearing and refresh operations
    - Emit real-time context update events via WebSocket
    """
    
    def __init__(self, repository: ContextRepository, socket_server=None):
        """
        Initialize Context Service.
        
        Args:
            repository: ContextRepository instance for data persistence
            socket_server: Optional SocketServer instance for WebSocket events
        """
        self.repository = repository
        self.socket_server = socket_server
        self._lock = Lock()  # Thread safety for buffer operations
        
        logger.info("Context Service initialized")
    
    def add_chat_message(self, message: ChatMessage) -> None:
        """
        Add message to chat buffer, removing oldest if at limit.
        Implements FIFO buffer logic.
        
        Args:
            message: ChatMessage object to add
        """
        with self._lock:
            try:
                # Get current configuration
                config = self.repository.get_config()
                limit = config.chat_message_limit
                
                # Get current messages
                current_messages = self.repository.get_recent_chat_messages(limit)
                
                # Save new message
                self.repository.save_chat_message(message)
                logger.debug(f"Added chat message from {message.username}: {message.message[:50]}...")
                
                # If we're at or over limit, remove oldest messages
                if len(current_messages) >= limit:
                    # The repository will naturally limit to the most recent messages
                    # when we query, so older messages remain in DB but won't be retrieved
                    pass
                
                # Emit WebSocket event for real-time update
                if self.socket_server:
                    self._emit_context_updated('chat_message', message.to_dict())
                
            except Exception as e:
                logger.error(f"Failed to add chat message: {e}", exc_info=True)
                raise
    
    def add_transcript_segment(self, segment: TranscriptSegment) -> None:
        """
        Append transcript text, trimming if exceeds max size.
        
        Args:
            segment: TranscriptSegment object to append
        """
        with self._lock:
            try:
                # Save segment to database
                self.repository.save_transcript_segment(segment)
                logger.debug(f"Added transcript segment: {segment.text[:50]}...")
                
                # Get current configuration
                config = self.repository.get_config()
                
                # Check if we need to trim (repository handles this on retrieval)
                transcript_text, segments = self.repository.get_recent_transcript(
                    config.transcript_char_limit
                )
                
                # Emit WebSocket event for real-time update
                if self.socket_server:
                    self._emit_context_updated('transcript_segment', segment.to_dict())
                
            except Exception as e:
                logger.error(f"Failed to add transcript segment: {e}", exc_info=True)
                raise
    
    def get_current_context(self) -> ContextData:
        """
        Retrieve current chat messages and transcript for prompt assembly.
        
        Returns:
            ContextData object with current context state
        """
        try:
            # Get current configuration
            config = self.repository.get_config()
            
            # Get chat messages
            chat_messages = self.repository.get_recent_chat_messages(
                config.chat_message_limit
            )
            
            # Get transcript
            transcript_text, transcript_segments = self.repository.get_recent_transcript(
                config.transcript_char_limit
            )
            
            context = ContextData(
                chat_messages=chat_messages,
                transcript_text=transcript_text,
                transcript_segments=transcript_segments,
                total_chat_messages=len(chat_messages),
                total_transcript_chars=len(transcript_text),
                retrieved_at=datetime.now()
            )
            
            logger.debug(f"Retrieved current context: {len(chat_messages)} messages, "
                        f"{len(transcript_text)} transcript chars")
            
            return context
            
        except Exception as e:
            logger.error(f"Failed to get current context: {e}", exc_info=True)
            raise
    
    def create_snapshot(self, transaction_id: str) -> str:
        """
        Create immutable snapshot of current context.
        
        Args:
            transaction_id: ID of transaction using this context
            
        Returns:
            Snapshot ID (UUID)
        """
        try:
            # Get current context
            context = self.get_current_context()
            
            # Get current configuration
            config = self.repository.get_config()
            
            # Create snapshot
            snapshot_id = str(uuid.uuid4())
            snapshot = ContextSnapshot(
                id=snapshot_id,
                transaction_id=transaction_id,
                chat_messages=context.chat_messages.copy(),
                transcript_text=context.transcript_text,
                transcript_segments=context.transcript_segments.copy(),
                created_at=datetime.now(),
                config_at_snapshot=config
            )
            
            # Save snapshot
            self.repository.create_snapshot(snapshot)
            
            logger.info(f"Created context snapshot {snapshot_id} for transaction {transaction_id}")
            
            # Emit WebSocket event for snapshot creation
            if self.socket_server:
                self._emit_snapshot_created(snapshot_id, transaction_id)
            
            return snapshot_id
            
        except Exception as e:
            logger.error(f"Failed to create snapshot: {e}", exc_info=True)
            raise
    
    def get_snapshot(self, snapshot_id: str) -> Optional[ContextSnapshot]:
        """
        Retrieve frozen context snapshot by ID.
        
        Args:
            snapshot_id: ID of snapshot to retrieve
            
        Returns:
            ContextSnapshot object or None if not found
        """
        try:
            snapshot = self.repository.get_snapshot(snapshot_id)
            
            if snapshot:
                logger.debug(f"Retrieved snapshot {snapshot_id}")
            else:
                logger.warning(f"Snapshot {snapshot_id} not found")
            
            return snapshot
            
        except Exception as e:
            logger.error(f"Failed to get snapshot: {e}", exc_info=True)
            raise
    
    def clear_chat_context(self, cleared_by: str = 'admin') -> None:
        """
        Remove all messages from chat buffer.
        Logs the clear operation.
        
        Args:
            cleared_by: Who initiated the clear operation ('admin' or 'system')
        """
        with self._lock:
            try:
                # Count ALL items in database before clearing (not just buffer limit)
                items_cleared = self.repository.count_all_chat_messages()
                
                # Clear messages
                self.repository.clear_chat_messages()
                
                # Log the clear operation
                clear_log = ClearOperationLog(
                    id=str(uuid.uuid4()),
                    operation_type='chat',
                    timestamp=datetime.now(),
                    cleared_by=cleared_by,
                    items_cleared=items_cleared
                )
                self.repository.save_clear_log(clear_log)
                
                logger.info(f"Chat context cleared by {cleared_by}: {items_cleared} messages removed")
                
                # Emit WebSocket event
                if self.socket_server:
                    self._emit_context_cleared('chat')
                
            except Exception as e:
                logger.error(f"Failed to clear chat context: {e}", exc_info=True)
                raise
    
    def clear_transcript_context(self, cleared_by: str = 'admin') -> None:
        """
        Remove all text from transcript buffer.
        Logs the clear operation.
        
        Args:
            cleared_by: Who initiated the clear operation ('admin' or 'system')
        """
        with self._lock:
            try:
                # Count ALL items in database before clearing (not just buffer limit)
                items_cleared = self.repository.count_all_transcript_segments()
                
                # Clear transcript
                self.repository.clear_transcript_segments()
                
                # Log the clear operation
                clear_log = ClearOperationLog(
                    id=str(uuid.uuid4()),
                    operation_type='transcript',
                    timestamp=datetime.now(),
                    cleared_by=cleared_by,
                    items_cleared=items_cleared
                )
                self.repository.save_clear_log(clear_log)
                
                logger.info(f"Transcript context cleared by {cleared_by}: {items_cleared} segments removed")
                
                # Emit WebSocket event
                if self.socket_server:
                    self._emit_context_cleared('transcript')
                
            except Exception as e:
                logger.error(f"Failed to clear transcript context: {e}", exc_info=True)
                raise
    
    def update_config(self, config: ContextConfig) -> None:
        """
        Update context window parameters.
        Validates configuration before applying.
        
        Args:
            config: ContextConfig object with new settings
            
        Raises:
            ValueError: If configuration is invalid
        """
        try:
            # Validate configuration
            is_valid, error_message = config.validate()
            if not is_valid:
                raise ValueError(f"Invalid configuration: {error_message}")
            
            # Save configuration
            self.repository.save_config(config)
            
            logger.info(f"Configuration updated: chat_limit={config.chat_message_limit}, "
                       f"transcript_limit={config.transcript_char_limit}")
            
            # Emit WebSocket event
            if self.socket_server:
                self._emit_config_updated(config)
            
        except Exception as e:
            logger.error(f"Failed to update configuration: {e}", exc_info=True)
            raise
    
    def get_config(self) -> ContextConfig:
        """
        Get current context configuration.
        
        Returns:
            ContextConfig object with current settings
        """
        try:
            config = self.repository.get_config()
            return config
        except Exception as e:
            logger.error(f"Failed to get configuration: {e}", exc_info=True)
            raise
    
    def get_clear_logs(self, limit: int = 50) -> List[ClearOperationLog]:
        """
        Get recent clear operation logs.
        
        Args:
            limit: Maximum number of logs to retrieve
            
        Returns:
            List of ClearOperationLog objects
        """
        try:
            logs = self.repository.get_recent_clear_logs(limit)
            return logs
        except Exception as e:
            logger.error(f"Failed to get clear logs: {e}", exc_info=True)
            raise
    
    # WebSocket Event Emission Methods
    
    def _emit_context_updated(self, update_type: str, data: dict) -> None:
        """
        Emit context_updated event via WebSocket.
        
        Args:
            update_type: Type of update ('chat_message' or 'transcript_segment')
            data: Update data dictionary
        """
        if not self.socket_server or not self.socket_server.socketio:
            return
        
        try:
            payload = {
                'event': 'context_updated',
                'data': {
                    'type': update_type,
                    'update': data,
                    'timestamp': datetime.now().isoformat()
                }
            }
            
            self.socket_server.socketio.emit('context_updated', payload, room='context')
            logger.debug(f"Emitted context_updated event: {update_type}")
            
        except Exception as e:
            logger.error(f"Failed to emit context_updated event: {e}", exc_info=True)
    
    def _emit_context_cleared(self, clear_type: str) -> None:
        """
        Emit context_cleared event via WebSocket.
        
        Args:
            clear_type: Type of clear operation ('chat' or 'transcript')
        """
        if not self.socket_server or not self.socket_server.socketio:
            return
        
        try:
            payload = {
                'event': 'context_cleared',
                'data': {
                    'type': clear_type,
                    'timestamp': datetime.now().isoformat()
                }
            }
            
            self.socket_server.socketio.emit('context_cleared', payload, room='context')
            logger.debug(f"Emitted context_cleared event: {clear_type}")
            
        except Exception as e:
            logger.error(f"Failed to emit context_cleared event: {e}", exc_info=True)
    
    def _emit_config_updated(self, config: ContextConfig) -> None:
        """
        Emit context_config_updated event via WebSocket.
        
        Args:
            config: Updated ContextConfig object
        """
        if not self.socket_server or not self.socket_server.socketio:
            return
        
        try:
            payload = {
                'event': 'context_config_updated',
                'data': {
                    'config': config.to_dict(),
                    'timestamp': datetime.now().isoformat()
                }
            }
            
            self.socket_server.socketio.emit('context_config_updated', payload, room='context')
            logger.debug("Emitted context_config_updated event")
            
        except Exception as e:
            logger.error(f"Failed to emit context_config_updated event: {e}", exc_info=True)
    
    def _emit_snapshot_created(self, snapshot_id: str, transaction_id: str) -> None:
        """
        Emit context_snapshot_created event via WebSocket.
        
        Args:
            snapshot_id: ID of created snapshot
            transaction_id: ID of associated transaction
        """
        if not self.socket_server or not self.socket_server.socketio:
            return
        
        try:
            payload = {
                'event': 'context_snapshot_created',
                'data': {
                    'snapshot_id': snapshot_id,
                    'transaction_id': transaction_id,
                    'timestamp': datetime.now().isoformat()
                }
            }
            
            self.socket_server.socketio.emit('context_snapshot_created', payload, room='context')
            logger.debug(f"Emitted context_snapshot_created event: {snapshot_id}")
            
        except Exception as e:
            logger.error(f"Failed to emit context_snapshot_created event: {e}", exc_info=True)
    
    def emit_context_flash(self, transaction_id: str, snapshot_id: str) -> None:
        """
        Emit context_flash event when AI uses context.
        This is called externally when a transaction uses context.
        
        Args:
            transaction_id: ID of transaction that used context
            snapshot_id: ID of context snapshot used
        """
        if not self.socket_server or not self.socket_server.socketio:
            return
        
        try:
            payload = {
                'event': 'context_flash',
                'data': {
                    'transaction_id': transaction_id,
                    'snapshot_id': snapshot_id,
                    'timestamp': datetime.now().isoformat()
                }
            }
            
            self.socket_server.socketio.emit('context_flash', payload, room='context')
            logger.debug(f"Emitted context_flash event for transaction {transaction_id}")
            
        except Exception as e:
            logger.error(f"Failed to emit context_flash event: {e}", exc_info=True)
