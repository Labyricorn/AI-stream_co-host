"""
Transaction repository for database operations.
Implements CRUD operations and query methods for transactions.
"""
import sqlite3
import json
import logging
from datetime import datetime
from typing import List, Optional, Dict, Any
from pathlib import Path

from models.transaction import Transaction

logger = logging.getLogger(__name__)


def init_database(db_path: str) -> None:
    """
    Initialize database schema if not exists.
    Creates transactions and config tables with appropriate indexes.
    
    Args:
        db_path: Path to SQLite database file
    """
    try:
        logger.info(f"Initializing database at {db_path}")
        # Ensure directory exists
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
    except Exception as e:
        logger.error(f"Failed to connect to database: {e}", exc_info=True)
        raise
    
    # Create transactions table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id TEXT PRIMARY KEY,
            created_at TIMESTAMP NOT NULL,
            updated_at TIMESTAMP NOT NULL,
            status TEXT NOT NULL,
            trigger_source TEXT NOT NULL,
            trigger_user TEXT,
            trigger_message TEXT NOT NULL,
            trigger_timestamp TIMESTAMP NOT NULL,
            trigger_metadata TEXT,
            system_prompt TEXT,
            user_input TEXT,
            final_prompt TEXT,
            prompt_assembled_at TIMESTAMP,
            ai_response_raw TEXT,
            ai_model TEXT,
            ai_response_received_at TIMESTAMP,
            ai_error TEXT,
            outbound_message TEXT,
            outbound_destination TEXT,
            outbound_sent_at TIMESTAMP,
            outbound_confirmed INTEGER DEFAULT 0,
            outbound_error TEXT,
            processing_duration_ms INTEGER,
            stage_durations TEXT,
            context_snapshot_id TEXT,
            context_included INTEGER DEFAULT 0
        )
    ''')
    
    # Create indexes for performance
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_created_at ON transactions(created_at DESC)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_status ON transactions(status)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_trigger_source ON transactions(trigger_source)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_trigger_user ON transactions(trigger_user)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_transactions_context_snapshot ON transactions(context_snapshot_id)')
    
    # Create config table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS config (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TIMESTAMP NOT NULL
        )
    ''')
    
    try:
        conn.commit()
        logger.info("Database schema initialized successfully")
    except Exception as e:
        logger.error(f"Failed to commit database schema: {e}", exc_info=True)
        raise
    finally:
        conn.close()


class TransactionRepository:
    """
    Repository for transaction data access.
    Handles all database operations for transactions.
    """
    
    def __init__(self, db_path: str):
        """
        Initialize repository with database path.
        
        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        init_database(db_path)
    
    def _get_connection(self) -> sqlite3.Connection:
        """
        Get database connection with row factory.
        
        Returns:
            SQLite connection object
            
        Raises:
            sqlite3.Error: If connection fails
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            return conn
        except sqlite3.Error as e:
            logger.error(f"Failed to connect to database at {self.db_path}: {e}", exc_info=True)
            raise
    
    def _row_to_transaction(self, row: sqlite3.Row) -> Transaction:
        """
        Convert database row to Transaction object.
        
        Args:
            row: SQLite row object
            
        Returns:
            Transaction object
        """
        data = dict(row)
        
        # Parse JSON fields
        if data.get('trigger_metadata'):
            data['trigger_metadata'] = json.loads(data['trigger_metadata'])
        else:
            data['trigger_metadata'] = {}
        
        if data.get('stage_durations'):
            data['stage_durations'] = json.loads(data['stage_durations'])
        else:
            data['stage_durations'] = {}
        
        # Convert boolean
        data['outbound_confirmed'] = bool(data.get('outbound_confirmed', 0))
        data['context_included'] = bool(data.get('context_included', 0))
        
        return Transaction.from_dict(data)
    
    def create(self, transaction: Transaction) -> str:
        """
        Insert new transaction into database.
        
        Args:
            transaction: Transaction object to insert
            
        Returns:
            Transaction ID
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO transactions (
                id, created_at, updated_at, status,
                trigger_source, trigger_user, trigger_message, trigger_timestamp, trigger_metadata,
                system_prompt, user_input, final_prompt, prompt_assembled_at,
                ai_response_raw, ai_model, ai_response_received_at, ai_error,
                outbound_message, outbound_destination, outbound_sent_at, 
                outbound_confirmed, outbound_error,
                processing_duration_ms, stage_durations,
                context_snapshot_id, context_included
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            transaction.id,
            transaction.created_at.isoformat(),
            transaction.updated_at.isoformat(),
            transaction.status,
            transaction.trigger_source,
            transaction.trigger_user,
            transaction.trigger_message,
            transaction.trigger_timestamp.isoformat(),
            json.dumps(transaction.trigger_metadata),
            transaction.system_prompt,
            transaction.user_input,
            transaction.final_prompt,
            transaction.prompt_assembled_at.isoformat() if transaction.prompt_assembled_at else None,
            transaction.ai_response_raw,
            transaction.ai_model,
            transaction.ai_response_received_at.isoformat() if transaction.ai_response_received_at else None,
            transaction.ai_error,
            transaction.outbound_message,
            transaction.outbound_destination,
            transaction.outbound_sent_at.isoformat() if transaction.outbound_sent_at else None,
            1 if transaction.outbound_confirmed else 0,
            transaction.outbound_error,
            transaction.processing_duration_ms,
            json.dumps(transaction.stage_durations),
            transaction.context_snapshot_id,
            1 if transaction.context_included else 0
        ))
        
        conn.commit()
        conn.close()
        
        return transaction.id

    def update(self, transaction_id: str, updates: Dict[str, Any]) -> None:
        """
        Update transaction fields.
        
        Args:
            transaction_id: ID of transaction to update
            updates: Dictionary of field names and values to update
        """
        if not updates:
            return
        
        # Always update the updated_at timestamp
        updates['updated_at'] = datetime.now().isoformat()
        
        # Handle JSON serialization for dict fields
        if 'trigger_metadata' in updates and isinstance(updates['trigger_metadata'], dict):
            updates['trigger_metadata'] = json.dumps(updates['trigger_metadata'])
        
        if 'stage_durations' in updates and isinstance(updates['stage_durations'], dict):
            updates['stage_durations'] = json.dumps(updates['stage_durations'])
        
        # Handle datetime serialization
        for key, value in updates.items():
            if isinstance(value, datetime):
                updates[key] = value.isoformat()
        
        # Handle boolean conversion
        if 'outbound_confirmed' in updates:
            updates['outbound_confirmed'] = 1 if updates['outbound_confirmed'] else 0
        
        if 'context_included' in updates:
            updates['context_included'] = 1 if updates['context_included'] else 0
        
        # Build UPDATE query
        set_clause = ', '.join([f"{key} = ?" for key in updates.keys()])
        values = list(updates.values())
        values.append(transaction_id)
        
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute(
            f"UPDATE transactions SET {set_clause} WHERE id = ?",
            values
        )
        
        conn.commit()
        conn.close()
    
    def get_by_id(self, transaction_id: str) -> Optional[Transaction]:
        """
        Retrieve transaction by ID.
        
        Args:
            transaction_id: ID of transaction to retrieve
            
        Returns:
            Transaction object or None if not found
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM transactions WHERE id = ?", (transaction_id,))
        row = cursor.fetchone()
        
        conn.close()
        
        if row:
            return self._row_to_transaction(row)
        return None
    
    def get_recent(self, limit: int = 50) -> List[Transaction]:
        """
        Get most recent transactions.
        
        Args:
            limit: Maximum number of transactions to return
            
        Returns:
            List of Transaction objects ordered by created_at DESC
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute(
            "SELECT * FROM transactions ORDER BY created_at DESC LIMIT ?",
            (limit,)
        )
        rows = cursor.fetchall()
        
        conn.close()
        
        return [self._row_to_transaction(row) for row in rows]
    
    def search(self, filters: Dict[str, Any]) -> List[Transaction]:
        """
        Search transactions with filters.
        
        Supported filters:
        - text: Search across all text fields
        - trigger_source: Filter by trigger source
        - trigger_user: Filter by trigger user
        - status: Filter by status
        - start_date: Filter by created_at >= start_date
        - end_date: Filter by created_at <= end_date
        
        Args:
            filters: Dictionary of filter criteria
            
        Returns:
            List of matching Transaction objects
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        query = "SELECT * FROM transactions WHERE 1=1"
        params = []
        
        # Text search across multiple fields
        if 'text' in filters and filters['text']:
            text_search = f"%{filters['text']}%"
            query += """ AND (
                trigger_message LIKE ? OR
                trigger_user LIKE ? OR
                user_input LIKE ? OR
                ai_response_raw LIKE ? OR
                outbound_message LIKE ?
            )"""
            params.extend([text_search] * 5)
        
        # Trigger source filter
        if 'trigger_source' in filters and filters['trigger_source']:
            query += " AND trigger_source = ?"
            params.append(filters['trigger_source'])
        
        # Trigger user filter
        if 'trigger_user' in filters and filters['trigger_user']:
            query += " AND trigger_user = ?"
            params.append(filters['trigger_user'])
        
        # Status filter
        if 'status' in filters and filters['status']:
            query += " AND status = ?"
            params.append(filters['status'])
        
        # Date range filters
        if 'start_date' in filters and filters['start_date']:
            start_date = filters['start_date']
            if isinstance(start_date, datetime):
                start_date = start_date.isoformat()
            query += " AND created_at >= ?"
            params.append(start_date)
        
        if 'end_date' in filters and filters['end_date']:
            end_date = filters['end_date']
            if isinstance(end_date, datetime):
                end_date = end_date.isoformat()
            query += " AND created_at <= ?"
            params.append(end_date)
        
        # Order by most recent first
        query += " ORDER BY created_at DESC"
        
        # Optional limit
        if 'limit' in filters and filters['limit']:
            query += " LIMIT ?"
            params.append(filters['limit'])
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        conn.close()
        
        return [self._row_to_transaction(row) for row in rows]
    
    def archive_old(self, keep_count: int = 10000) -> int:
        """
        Archive transactions beyond keep_count.
        Keeps only the most recent keep_count transactions.
        
        Args:
            keep_count: Number of most recent transactions to keep
            
        Returns:
            Number of transactions archived (deleted)
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        # Count total transactions
        cursor.execute("SELECT COUNT(*) as count FROM transactions")
        total_count = cursor.fetchone()['count']
        
        if total_count <= keep_count:
            conn.close()
            return 0
        
        # Get the created_at timestamp of the keep_count-th most recent transaction
        cursor.execute(
            "SELECT created_at FROM transactions ORDER BY created_at DESC LIMIT 1 OFFSET ?",
            (keep_count - 1,)
        )
        cutoff_row = cursor.fetchone()
        
        if not cutoff_row:
            conn.close()
            return 0
        
        cutoff_timestamp = cutoff_row['created_at']
        
        # Delete transactions older than cutoff
        cursor.execute(
            "DELETE FROM transactions WHERE created_at < ?",
            (cutoff_timestamp,)
        )
        
        archived_count = cursor.rowcount
        
        conn.commit()
        conn.close()
        
        return archived_count
    
    def count(self) -> int:
        """
        Get total count of transactions.
        
        Returns:
            Total number of transactions in database
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) as count FROM transactions")
        count = cursor.fetchone()['count']
        
        conn.close()
        
        return count
