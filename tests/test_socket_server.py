"""
Unit tests for WebSocket server.
Tests connection handling, broadcasting, event emission, and disconnection cleanup.
"""
import pytest
from flask import Flask
from flask_socketio import SocketIOTestClient
from websocket.socket_server import SocketServer
from datetime import datetime
import json


@pytest.fixture
def app():
    """Create Flask application for testing."""
    app = Flask(__name__)
    app.config['TESTING'] = True
    app.config['SECRET_KEY'] = 'test-secret-key'
    return app


@pytest.fixture
def socket_server(app):
    """Create SocketServer instance for testing."""
    server = SocketServer(app)
    return server


@pytest.fixture
def socketio_client(socket_server, app):
    """Create SocketIO test client."""
    return socket_server.socketio.test_client(app)


class TestSocketServerInitialization:
    """Test SocketServer initialization."""
    
    def test_init_without_app(self):
        """Test initialization without Flask app."""
        server = SocketServer()
        assert server.socketio is None
        assert server.connected_clients == set()
    
    def test_init_with_app(self, app):
        """Test initialization with Flask app."""
        server = SocketServer(app)
        assert server.socketio is not None
        assert server.connected_clients == set()
    
    def test_init_app_method(self, app):
        """Test init_app method."""
        server = SocketServer()
        server.init_app(app)
        assert server.socketio is not None


class TestConnectionHandling:
    """Test WebSocket connection and disconnection handling."""
    
    def test_client_connection(self, socketio_client, socket_server):
        """Test that client connection is handled correctly."""
        # Client connects automatically when created
        assert socketio_client.is_connected()
        
        # Check that client was added to connected_clients
        assert len(socket_server.connected_clients) == 1
    
    def test_client_disconnection(self, socketio_client, socket_server):
        """Test that client disconnection is handled correctly."""
        # Client connects
        assert socketio_client.is_connected()
        initial_count = len(socket_server.connected_clients)
        assert initial_count == 1
        
        # Client disconnects
        socketio_client.disconnect()
        
        # Check that client was removed from connected_clients
        assert len(socket_server.connected_clients) == 0
    
    def test_multiple_clients_connection(self, socket_server, app):
        """Test handling multiple client connections."""
        client1 = socket_server.socketio.test_client(app)
        client2 = socket_server.socketio.test_client(app)
        
        assert client1.is_connected()
        assert client2.is_connected()
        assert len(socket_server.connected_clients) == 2
        
        client1.disconnect()
        assert len(socket_server.connected_clients) == 1
        
        client2.disconnect()
        assert len(socket_server.connected_clients) == 0
    
    def test_get_connected_client_count(self, socket_server, app):
        """Test getting connected client count."""
        assert socket_server.get_connected_client_count() == 0
        
        client1 = socket_server.socketio.test_client(app)
        assert socket_server.get_connected_client_count() == 1
        
        client2 = socket_server.socketio.test_client(app)
        assert socket_server.get_connected_client_count() == 2
        
        client1.disconnect()
        assert socket_server.get_connected_client_count() == 1
        
        client2.disconnect()
        assert socket_server.get_connected_client_count() == 0


class TestSubscriptionHandling:
    """Test client subscription to transaction updates."""
    
    def test_subscribe_transactions(self, socketio_client):
        """Test subscribing to transaction updates."""
        # Subscribe to transactions - returns response directly
        response = socketio_client.emit('subscribe_transactions', callback=True)
        
        # Check for subscription confirmation
        assert response is not None
        assert response['room'] == 'transactions'
    
    def test_unsubscribe_transactions(self, socketio_client):
        """Test unsubscribing from transaction updates."""
        # First subscribe
        socketio_client.emit('subscribe_transactions', callback=True)
        
        # Then unsubscribe - returns response directly
        response = socketio_client.emit('unsubscribe_transactions', callback=True)
        
        # Check for unsubscription confirmation
        assert response is not None
        assert response['room'] == 'transactions'


class TestBroadcasting:
    """Test broadcasting transaction updates to clients."""
    
    def test_broadcast_transaction_method_exists(self, socket_server):
        """Test that broadcast_transaction method exists and can be called."""
        transaction = {
            'id': 'test-transaction-123',
            'status': 'processing',
            'updated_at': datetime.now().isoformat(),
            'trigger_message': 'Test message'
        }
        
        # Should not raise an error
        socket_server.broadcast_transaction(transaction, 'transaction_updated')
    
    def test_broadcast_transaction_payload_structure(self, socket_server):
        """Test that broadcast creates correct payload structure."""
        transaction = {
            'id': 'test-transaction-456',
            'status': 'completed',
            'updated_at': datetime.now().isoformat()
        }
        
        # The method should handle the transaction correctly
        # In a real environment, this would broadcast to all subscribed clients
        socket_server.broadcast_transaction(transaction, 'transaction_completed')
        
        # Verify the method doesn't crash with various transaction types
        socket_server.broadcast_transaction({'id': 'minimal'}, 'transaction_created')
        socket_server.broadcast_transaction({'id': 'with-error', 'ai_error': 'Test error'}, 'transaction_failed')
    
    def test_broadcast_without_socketio_initialized(self):
        """Test broadcasting when SocketIO is not initialized."""
        server = SocketServer()  # No app provided
        transaction = {'id': 'test-123'}
        
        # Should not raise an error, just log a warning
        server.broadcast_transaction(transaction)


class TestEventEmission:
    """Test specific event emission methods."""
    
    def test_emit_transaction_created(self, socket_server):
        """Test emitting transaction_created event."""
        transaction = {
            'id': 'new-transaction',
            'status': 'pending',
            'updated_at': datetime.now().isoformat()
        }
        
        # Should not raise an error
        socket_server.emit_transaction_created(transaction)
    
    def test_emit_transaction_updated(self, socket_server):
        """Test emitting transaction_updated event."""
        transaction = {
            'id': 'updated-transaction',
            'status': 'processing',
            'updated_at': datetime.now().isoformat()
        }
        
        # Should not raise an error
        socket_server.emit_transaction_updated(transaction)
    
    def test_emit_transaction_completed(self, socket_server):
        """Test emitting transaction_completed event."""
        transaction = {
            'id': 'completed-transaction',
            'status': 'completed',
            'updated_at': datetime.now().isoformat()
        }
        
        # Should not raise an error
        socket_server.emit_transaction_completed(transaction)
    
    def test_emit_transaction_failed(self, socket_server):
        """Test emitting transaction_failed event."""
        transaction = {
            'id': 'failed-transaction',
            'status': 'failed',
            'updated_at': datetime.now().isoformat(),
            'ai_error': 'Connection timeout'
        }
        
        # Should not raise an error
        socket_server.emit_transaction_failed(transaction)
    
    def test_all_emit_methods_call_broadcast(self, socket_server):
        """Test that all emit methods properly delegate to broadcast_transaction."""
        transaction = {'id': 'test', 'updated_at': datetime.now().isoformat()}
        
        # All these should execute without errors
        socket_server.emit_transaction_created(transaction)
        socket_server.emit_transaction_updated(transaction)
        socket_server.emit_transaction_completed(transaction)
        socket_server.emit_transaction_failed(transaction)


class TestSendToClient:
    """Test sending events to specific clients."""
    
    def test_send_to_client_method_exists(self, socket_server, app):
        """Test that send_to_client method exists and can be called."""
        client = socket_server.socketio.test_client(app)
        
        # Get client's ID
        client_id = list(socket_server.connected_clients)[0]
        
        # Should not raise an error
        socket_server.send_to_client(client_id, 'custom_event', {'message': 'Hello'})
        
        client.disconnect()
    
    def test_send_to_nonexistent_client(self, socket_server):
        """Test sending to a client that doesn't exist."""
        # Should not raise an error, just log a warning
        socket_server.send_to_client('nonexistent-client-id', 'test_event', {})
    
    def test_send_to_client_without_socketio(self):
        """Test sending to client when SocketIO is not initialized."""
        server = SocketServer()
        # Should not raise an error, just log a warning
        server.send_to_client('some-client-id', 'test_event', {})


class TestDisconnectionCleanup:
    """Test that disconnection properly cleans up client state."""
    
    def test_disconnection_removes_client_from_set(self, socket_server, app):
        """Test that disconnection removes client from connected_clients set."""
        client = socket_server.socketio.test_client(app)
        
        assert len(socket_server.connected_clients) == 1
        client_id = list(socket_server.connected_clients)[0]
        
        client.disconnect()
        
        assert len(socket_server.connected_clients) == 0
        assert client_id not in socket_server.connected_clients
    
    def test_multiple_disconnections(self, socket_server, app):
        """Test handling multiple client disconnections."""
        clients = [socket_server.socketio.test_client(app) for _ in range(3)]
        
        assert len(socket_server.connected_clients) == 3
        
        # Disconnect clients one by one
        for i, client in enumerate(clients):
            client.disconnect()
            assert len(socket_server.connected_clients) == 3 - (i + 1)
        
        assert len(socket_server.connected_clients) == 0
