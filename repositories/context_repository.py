"""
Context repository for database operations.
Implements CRUD operations for context messages, transcripts, snapshots, and configuration.
"""
import sqlite3
import json
import logging
from datetime import datetime
from typing import List, Optional, Dict, Any
from pathlib import Path

from models.context import ChatMessage, TranscriptSegment, ContextSnapshot, ContextConfig, ClearOperationLog

logger = logging.getLogger(__name__)


def migrate_database(db_path: str) -> None:
    """
    Add Phase 2 context tables to existing Phase 1 database.
    This migration is idempotent and safe to run multiple times.
    
    Args:
        db_path: Path to SQLite database file
    """
    try:
        logger.info(f"Running Phase 2 database migration on {db_path}")
        
        # Ensure directory exists
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Check if migration already completed
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='context_messages'")
        if cursor.fetchone():
            logger.info("Phase 2 migration already completed, skipping")
            conn.close()
            return
        
        logger.info("Creating context_messages table")
        cursor.execute('''
            CREATE TABLE context_messages (
                id TEXT PRIMARY KEY,
                username TEXT NOT NULL,
                message TEXT NOT NULL,
                timestamp TIMESTAMP NOT NULL,
                platform TEXT NOT NULL,
                metadata TEXT,
                created_at TIMESTAMP NOT NULL
            )
        ''')
        
        logger.info("Creating context_transcripts table")
        cursor.execute('''
            CREATE TABLE context_transcripts (
                id TEXT PRIMARY KEY,
                text TEXT NOT NULL,
                timestamp TIMESTAMP NOT NULL,
                confidence REAL,
                speaker TEXT,
                created_at TIMESTAMP NOT NULL
            )
        ''')
        
        logger.info("Creating context_snapshots table")
        cursor.execute('''
            CREATE TABLE context_snapshots (
                id TEXT PRIMARY KEY,
                transaction_id TEXT NOT NULL,
                chat_messages_json TEXT NOT NULL,
                transcript_text TEXT NOT NULL,
                transcript_segments_json TEXT NOT NULL,
                config_json TEXT NOT NULL,
                created_at TIMESTAMP NOT NULL,
                FOREIGN KEY (transaction_id) REFERENCES transactions(id)
            )
        ''')
        
        logger.info("Creating context_config table")
        cursor.execute('''
            CREATE TABLE context_config (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TIMESTAMP NOT NULL,
                updated_by TEXT NOT NULL
            )
        ''')
        
        logger.info("Creating context_clear_logs table")
        cursor.execute('''
            CREATE TABLE context_clear_logs (
                id TEXT PRIMARY KEY,
                operation_type TEXT NOT NULL,
                timestamp TIMESTAMP NOT NULL,
                cleared_by TEXT NOT NULL,
                items_cleared INTEGER DEFAULT 0
            )
        ''')
        
        # Create indexes for performance
        logger.info("Creating indexes")
        cursor.execute('CREATE INDEX idx_context_messages_created_at ON context_messages(created_at DESC)')
        cursor.execute('CREATE INDEX idx_context_messages_timestamp ON context_messages(timestamp DESC)')
        cursor.execute('CREATE INDEX idx_context_transcripts_created_at ON context_transcripts(created_at DESC)')
        cursor.execute('CREATE INDEX idx_context_transcripts_timestamp ON context_transcripts(timestamp DESC)')
        cursor.execute('CREATE INDEX idx_context_snapshots_transaction ON context_snapshots(transaction_id)')
        cursor.execute('CREATE INDEX idx_context_snapshots_created_at ON context_snapshots(created_at DESC)')
        cursor.execute('CREATE INDEX idx_context_clear_logs_timestamp ON context_clear_logs(timestamp DESC)')
        
        # Alter transactions table to add context fields (only if table exists)
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='transactions'")
        if cursor.fetchone():
            logger.info("Adding context fields to transactions table")
            try:
                cursor.execute('ALTER TABLE transactions ADD COLUMN context_snapshot_id TEXT')
            except sqlite3.OperationalError as e:
                if 'duplicate column name' not in str(e).lower():
                    raise
                logger.info("context_snapshot_id column already exists")
            
            try:
                cursor.execute('ALTER TABLE transactions ADD COLUMN context_included INTEGER DEFAULT 0')
            except sqlite3.OperationalError as e:
                if 'duplicate column name' not in str(e).lower():
                    raise
                logger.info("context_included column already exists")
            
            # Create index for context snapshot lookups
            try:
                cursor.execute('CREATE INDEX idx_transactions_context_snapshot ON transactions(context_snapshot_id)')
            except sqlite3.OperationalError as e:
                if 'already exists' not in str(e).lower():
                    raise
                logger.info("idx_transactions_context_snapshot index already exists")
        else:
            logger.info("Transactions table does not exist yet, skipping context field migration")
        
        # Insert default configuration
        logger.info("Inserting default configuration")
        cursor.execute('''
            INSERT INTO context_config (key, value, updated_at, updated_by)
            VALUES ('chat_message_limit', '15', ?, 'system')
        ''', (datetime.now().isoformat(),))
        
        cursor.execute('''
            INSERT INTO context_config (key, value, updated_at, updated_by)
            VALUES ('transcript_char_limit', '2000', ?, 'system')
        ''', (datetime.now().isoformat(),))
        
        conn.commit()
        logger.info("Phase 2 database migration completed successfully")
        
    except Exception as e:
        logger.error(f"Failed to migrate database: {e}", exc_info=True)
        raise
    finally:
        conn.close()


class ContextRepository:
    """
    Repository for context data access.
    Handles all database operations for context management.
    """
    
    def __init__(self, db_path: str):
        """
        Initialize repository with database path.
        Runs migration if needed.
        
        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        migrate_database(db_path)
    
    def _get_connection(self) -> sqlite3.Connection:
        """
        Get database connection with row factory.
        
        Returns:
            SQLite connection object
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            return conn
        except sqlite3.Error as e:
            logger.error(f"Failed to connect to database at {self.db_path}: {e}", exc_info=True)
            raise
    
    # Chat Message Operations
    
    def save_chat_message(self, message: ChatMessage) -> None:
        """
        Persist chat message to database.
        
        Args:
            message: ChatMessage object to save
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO context_messages (
                id, username, message, timestamp, platform, metadata, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            message.id,
            message.username,
            message.message,
            message.timestamp.isoformat(),
            message.platform,
            json.dumps(message.metadata),
            message.created_at.isoformat()
        ))
        
        conn.commit()
        conn.close()
    
    def get_recent_chat_messages(self, limit: int) -> List[ChatMessage]:
        """
        Retrieve most recent chat messages.
        
        Args:
            limit: Maximum number of messages to retrieve
            
        Returns:
            List of ChatMessage objects ordered by created_at DESC
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM context_messages 
            ORDER BY created_at DESC 
            LIMIT ?
        ''', (limit,))
        
        rows = cursor.fetchall()
        conn.close()
        
        messages = []
        for row in rows:
            data = dict(row)
            messages.append(ChatMessage.from_dict(data))
        
        # Return in chronological order (oldest first)
        return list(reversed(messages))
    
    def count_all_chat_messages(self) -> int:
        """
        Count total number of chat messages in database.
        
        Returns:
            Total count of messages
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT COUNT(*) FROM context_messages')
        count = cursor.fetchone()[0]
        
        conn.close()
        return count
    
    def clear_chat_messages(self) -> None:
        """Delete all chat messages from buffer."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM context_messages')
        
        conn.commit()
        conn.close()
    
    # Transcript Operations
    
    def save_transcript_segment(self, segment: TranscriptSegment) -> None:
        """
        Persist transcript segment to database.
        
        Args:
            segment: TranscriptSegment object to save
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO context_transcripts (
                id, text, timestamp, confidence, speaker, created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
        ''', (
            segment.id,
            segment.text,
            segment.timestamp.isoformat(),
            segment.confidence,
            segment.speaker,
            segment.created_at.isoformat()
        ))
        
        conn.commit()
        conn.close()
    
    def get_recent_transcript(self, char_limit: int) -> tuple[str, List[TranscriptSegment]]:
        """
        Retrieve recent transcript text up to character limit.
        
        Args:
            char_limit: Maximum number of characters to retrieve
            
        Returns:
            Tuple of (concatenated_text, list of TranscriptSegment objects)
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM context_transcripts 
            ORDER BY created_at DESC
        ''')
        
        rows = cursor.fetchall()
        conn.close()
        
        # Build transcript from most recent segments (FIFO - keep newest, discard oldest)
        # Process from newest to oldest, collecting segments that fit
        segments_reversed = []
        total_chars = 0
        
        for row in rows:  # Already in DESC order (newest first)
            data = dict(row)
            segment = TranscriptSegment.from_dict(data)
            
            # Calculate space needed: segment text + space separator (if not first segment)
            space_needed = len(segment.text)
            if len(segments_reversed) > 0:
                space_needed += 1  # Account for space separator
            
            if total_chars + space_needed <= char_limit:
                segments_reversed.append(segment)
                total_chars += space_needed
            else:
                # No more room for complete segments
                break
        
        # Reverse to get chronological order (oldest first)
        segments = list(reversed(segments_reversed))
        
        transcript_text = ' '.join(seg.text for seg in segments)
        return transcript_text, segments
    
    def count_all_transcript_segments(self) -> int:
        """
        Count total number of transcript segments in database.
        
        Returns:
            Total count of segments
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT COUNT(*) FROM context_transcripts')
        count = cursor.fetchone()[0]
        
        conn.close()
        return count
    
    def clear_transcript_segments(self) -> None:
        """Delete all transcript segments from buffer."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM context_transcripts')
        
        conn.commit()
        conn.close()
    
    # Snapshot Operations
    
    def create_snapshot(self, snapshot: ContextSnapshot) -> str:
        """
        Save context snapshot.
        
        Args:
            snapshot: ContextSnapshot object to save
            
        Returns:
            Snapshot ID
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        chat_messages_json = json.dumps([msg.to_dict() for msg in snapshot.chat_messages])
        transcript_segments_json = json.dumps([seg.to_dict() for seg in snapshot.transcript_segments])
        config_json = json.dumps(snapshot.config_at_snapshot.to_dict() if snapshot.config_at_snapshot else {})
        
        cursor.execute('''
            INSERT INTO context_snapshots (
                id, transaction_id, chat_messages_json, transcript_text,
                transcript_segments_json, config_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            snapshot.id,
            snapshot.transaction_id,
            chat_messages_json,
            snapshot.transcript_text,
            transcript_segments_json,
            config_json,
            snapshot.created_at.isoformat()
        ))
        
        conn.commit()
        conn.close()
        
        return snapshot.id
    
    def get_snapshot(self, snapshot_id: str) -> Optional[ContextSnapshot]:
        """
        Retrieve snapshot by ID.
        
        Args:
            snapshot_id: ID of snapshot to retrieve
            
        Returns:
            ContextSnapshot object or None if not found
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM context_snapshots WHERE id = ?
        ''', (snapshot_id,))
        
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return None
        
        data = dict(row)
        
        # Parse JSON fields
        chat_messages = [ChatMessage.from_dict(msg) for msg in json.loads(data['chat_messages_json'])]
        transcript_segments = [TranscriptSegment.from_dict(seg) for seg in json.loads(data['transcript_segments_json'])]
        config_data = json.loads(data['config_json'])
        config = ContextConfig.from_dict(config_data) if config_data else None
        
        return ContextSnapshot(
            id=data['id'],
            transaction_id=data['transaction_id'],
            chat_messages=chat_messages,
            transcript_text=data['transcript_text'],
            transcript_segments=transcript_segments,
            created_at=datetime.fromisoformat(data['created_at']),
            config_at_snapshot=config
        )
    
    # Configuration Operations
    
    def save_config(self, config: ContextConfig) -> None:
        """
        Persist context configuration.
        
        Args:
            config: ContextConfig object to save
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        # Update or insert chat_message_limit
        cursor.execute('''
            INSERT OR REPLACE INTO context_config (key, value, updated_at, updated_by)
            VALUES ('chat_message_limit', ?, ?, ?)
        ''', (str(config.chat_message_limit), config.updated_at.isoformat(), config.updated_by))
        
        # Update or insert transcript_char_limit
        cursor.execute('''
            INSERT OR REPLACE INTO context_config (key, value, updated_at, updated_by)
            VALUES ('transcript_char_limit', ?, ?, ?)
        ''', (str(config.transcript_char_limit), config.updated_at.isoformat(), config.updated_by))
        
        conn.commit()
        conn.close()
    
    def get_config(self) -> ContextConfig:
        """
        Retrieve context configuration.
        
        Returns:
            ContextConfig object with current settings
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT key, value, updated_at, updated_by FROM context_config')
        rows = cursor.fetchall()
        conn.close()
        
        config_data = {}
        for row in rows:
            config_data[row['key']] = {
                'value': row['value'],
                'updated_at': row['updated_at'],
                'updated_by': row['updated_by']
            }
        
        # Get values with defaults
        chat_limit = int(config_data.get('chat_message_limit', {}).get('value', 15))
        transcript_limit = int(config_data.get('transcript_char_limit', {}).get('value', 2000))
        
        # Use the most recent update time
        updated_at = datetime.now()
        updated_by = 'system'
        
        if 'chat_message_limit' in config_data:
            updated_at = datetime.fromisoformat(config_data['chat_message_limit']['updated_at'])
            updated_by = config_data['chat_message_limit']['updated_by']
        
        return ContextConfig(
            chat_message_limit=chat_limit,
            transcript_char_limit=transcript_limit,
            updated_at=updated_at,
            updated_by=updated_by
        )
    
    # Clear Operation Log Operations
    
    def save_clear_log(self, log: ClearOperationLog) -> None:
        """
        Persist clear operation log to database.
        
        Args:
            log: ClearOperationLog object to save
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO context_clear_logs (
                id, operation_type, timestamp, cleared_by, items_cleared
            ) VALUES (?, ?, ?, ?, ?)
        ''', (
            log.id,
            log.operation_type,
            log.timestamp.isoformat(),
            log.cleared_by,
            log.items_cleared
        ))
        
        conn.commit()
        conn.close()
    
    def get_recent_clear_logs(self, limit: int = 50) -> List[ClearOperationLog]:
        """
        Retrieve recent clear operation logs.
        
        Args:
            limit: Maximum number of logs to retrieve
            
        Returns:
            List of ClearOperationLog objects ordered by timestamp DESC
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM context_clear_logs 
            ORDER BY timestamp DESC 
            LIMIT ?
        ''', (limit,))
        
        rows = cursor.fetchall()
        conn.close()
        
        logs = []
        for row in rows:
            data = dict(row)
            logs.append(ClearOperationLog.from_dict(data))
        
        return logs
