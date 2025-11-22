"""
WebSocket server for real-time transaction updates.
Manages WebSocket connections and broadcasts transaction events to connected clients.
"""
from flask_socketio import SocketIO, emit, join_room, leave_room
from flask import request
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


class SocketServer:
    """
    WebSocket server for broadcasting transaction updates to connected clients.
    Uses Flask-SocketIO for WebSocket communication.
    """
    
    def __init__(self, app=None):
        """
        Initialize the SocketServer.
        
        Args:
            app: Flask application instance (optional, can be set later with init_app)
        """
        self.socketio = None
        self.connected_clients = set()
        
        if app is not None:
            self.init_app(app)
    
    def init_app(self, app):
        """
        Initialize Flask-SocketIO with the Flask application.
        
        Args:
            app: Flask application instance
        """
        self.socketio = SocketIO(
            app,
            cors_allowed_origins="*",  # Configure appropriately for production
            async_mode='threading',
            logger=False,
            engineio_logger=False
        )
        
        # Register event handlers
        self._register_handlers()
        
        logger.info("WebSocket server initialized")
    
    def _register_handlers(self):
        """Register WebSocket event handlers."""
        
        @self.socketio.on('connect')
        def handle_connect():
            """Handle client connection."""
            client_id = request.sid
            self.connected_clients.add(client_id)
            logger.info(f"Client connected: {client_id}")
            
            # Send connection confirmation
            return {
                'status': 'connected',
                'client_id': client_id,
                'message': 'Successfully connected to Live Transaction Inspector'
            }
        
        @self.socketio.on('disconnect')
        def handle_disconnect():
            """Handle client disconnection."""
            client_id = request.sid
            if client_id in self.connected_clients:
                self.connected_clients.remove(client_id)
            logger.info(f"Client disconnected: {client_id}")
        
        @self.socketio.on('subscribe_transactions')
        def handle_subscribe():
            """Handle client subscription to transaction updates."""
            client_id = request.sid
            join_room('transactions')
            logger.info(f"Client {client_id} subscribed to transactions")
            return {'room': 'transactions'}
        
        @self.socketio.on('unsubscribe_transactions')
        def handle_unsubscribe():
            """Handle client unsubscription from transaction updates."""
            client_id = request.sid
            leave_room('transactions')
            logger.info(f"Client {client_id} unsubscribed from transactions")
            return {'room': 'transactions'}
        
        @self.socketio.on('subscribe_context')
        def handle_subscribe_context():
            """Handle client subscription to context updates."""
            client_id = request.sid
            join_room('context')
            logger.info(f"Client {client_id} subscribed to context")
            return {'room': 'context'}
        
        @self.socketio.on('unsubscribe_context')
        def handle_unsubscribe_context():
            """Handle client unsubscription from context updates."""
            client_id = request.sid
            leave_room('context')
            logger.info(f"Client {client_id} unsubscribed from context")
            return {'room': 'context'}
    
    def broadcast_transaction(self, transaction: Dict[str, Any], event_type: str = 'transaction_updated') -> None:
        """
        Broadcast transaction update to all connected clients.
        
        Args:
            transaction: Transaction data dictionary
            event_type: Type of event (transaction_created, transaction_updated, 
                       transaction_completed, transaction_failed)
        """
        if not self.socketio:
            logger.warning("SocketIO not initialized, cannot broadcast transaction")
            return
        
        payload = {
            'event': event_type,
            'data': {
                'transaction_id': transaction.get('id'),
                'timestamp': transaction.get('updated_at'),
                'transaction': transaction
            }
        }
        
        self.socketio.emit(event_type, payload, room='transactions')
        logger.debug(f"Broadcasted {event_type} for transaction {transaction.get('id')}")
    
    def send_to_client(self, client_id: str, event: str, data: Dict[str, Any]) -> None:
        """
        Send event to a specific client.
        
        Args:
            client_id: Client session ID
            event: Event name
            data: Event data dictionary
        """
        if not self.socketio:
            logger.warning("SocketIO not initialized, cannot send to client")
            return
        
        if client_id not in self.connected_clients:
            logger.warning(f"Client {client_id} not connected")
            return
        
        self.socketio.emit(event, data, room=client_id)
        logger.debug(f"Sent {event} to client {client_id}")
    
    def emit_transaction_created(self, transaction: Dict[str, Any]) -> None:
        """
        Emit transaction_created event.
        
        Args:
            transaction: Transaction data dictionary
        """
        self.broadcast_transaction(transaction, 'transaction_created')
    
    def emit_transaction_updated(self, transaction: Dict[str, Any]) -> None:
        """
        Emit transaction_updated event.
        
        Args:
            transaction: Transaction data dictionary
        """
        self.broadcast_transaction(transaction, 'transaction_updated')
    
    def emit_transaction_completed(self, transaction: Dict[str, Any]) -> None:
        """
        Emit transaction_completed event.
        
        Args:
            transaction: Transaction data dictionary
        """
        self.broadcast_transaction(transaction, 'transaction_completed')
    
    def emit_transaction_failed(self, transaction: Dict[str, Any]) -> None:
        """
        Emit transaction_failed event.
        
        Args:
            transaction: Transaction data dictionary
        """
        self.broadcast_transaction(transaction, 'transaction_failed')
    
    def get_connected_client_count(self) -> int:
        """
        Get the number of currently connected clients.
        
        Returns:
            Number of connected clients
        """
        return len(self.connected_clients)
    
    def run(self, app, host='0.0.0.0', port=5000, debug=False):
        """
        Run the WebSocket server.
        
        Args:
            app: Flask application instance
            host: Host address
            port: Port number
            debug: Debug mode flag
        """
        if not self.socketio:
            self.init_app(app)
        
        logger.info(f"Starting WebSocket server on {host}:{port}")
        self.socketio.run(app, host=host, port=port, debug=debug)
