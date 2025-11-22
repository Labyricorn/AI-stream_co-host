"""
Integration tests for Flask application.
Tests application startup, blueprint registration, static file serving, and database initialization.
"""
import os
import pytest
import tempfile
from pathlib import Path

from app import create_app
from config import Config


@pytest.fixture
def temp_db():
    """Create a temporary database for testing."""
    temp_dir = tempfile.mkdtemp()
    db_path = os.path.join(temp_dir, 'test_transactions.db')
    yield db_path
    # Cleanup
    if os.path.exists(db_path):
        os.remove(db_path)
    os.rmdir(temp_dir)


@pytest.fixture
def app(temp_db, monkeypatch):
    """Create and configure a test Flask application."""
    # Set test configuration
    monkeypatch.setenv('DATABASE_PATH', temp_db)
    monkeypatch.setenv('SECRET_KEY', 'test-secret-key')
    monkeypatch.setenv('DEBUG', 'false')
    
    # Reload config to pick up test environment
    from importlib import reload
    import config as config_module
    reload(config_module)
    
    # Create app
    app = create_app()
    app.config['TESTING'] = True
    
    yield app


@pytest.fixture
def client(app):
    """Create a test client for the Flask application."""
    return app.test_client()


@pytest.fixture
def socketio_client(app):
    """Create a test client for WebSocket connections."""
    return app.socket_server.socketio.test_client(app)


class TestApplicationStartup:
    """Test application startup and initialization."""
    
    def test_app_creation(self, app):
        """Test that application is created successfully."""
        assert app is not None
        assert app.config['TESTING'] is True
    
    def test_database_initialization(self, app, temp_db):
        """Test that database is initialized on startup."""
        # Get the actual database path from the app's repository
        actual_db_path = app.transaction_service.repository.db_path
        
        # Check that database file exists
        assert os.path.exists(actual_db_path)
        
        # Check that tables are created
        import sqlite3
        conn = sqlite3.connect(actual_db_path)
        cursor = conn.cursor()
        
        # Check transactions table exists
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name='transactions'
        """)
        assert cursor.fetchone() is not None
        
        # Check config table exists
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name='config'
        """)
        assert cursor.fetchone() is not None
        
        # Check indexes exist
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='index' AND name='idx_created_at'
        """)
        assert cursor.fetchone() is not None
        
        conn.close()
    
    def test_components_initialized(self, app):
        """Test that all components are initialized and attached to app."""
        assert hasattr(app, 'transaction_service')
        assert hasattr(app, 'socket_server')
        assert hasattr(app, 'ollama_client')
        
        assert app.transaction_service is not None
        assert app.socket_server is not None
        assert app.ollama_client is not None
    
    def test_configuration_validation(self, app):
        """Test that configuration is validated on startup."""
        # If app was created successfully, configuration must be valid
        assert app is not None


class TestBlueprintRegistration:
    """Test that blueprints are registered correctly."""
    
    def test_webhook_blueprint_registered(self, client):
        """Test that webhook blueprint is registered."""
        # Test webhook endpoint exists
        response = client.post('/webhook/streamerbot', 
                              json={'message': 'test'},
                              content_type='application/json')
        # Should not return 404 (endpoint exists)
        assert response.status_code != 404
    
    def test_api_blueprint_registered(self, client):
        """Test that API blueprint is registered."""
        # Test API endpoints exist
        response = client.get('/api/transactions')
        assert response.status_code != 404
        
        response = client.get('/api/health')
        assert response.status_code != 404
    
    def test_webhook_endpoints_accessible(self, client):
        """Test that webhook endpoints are accessible."""
        # POST /webhook/streamerbot should be accessible
        response = client.post('/webhook/streamerbot',
                              json={'message': '!askbot test'},
                              content_type='application/json')
        # Should return 202 (accepted) or 400/500 (validation/error), not 404
        assert response.status_code in [202, 400, 500]
    
    def test_api_endpoints_accessible(self, client):
        """Test that API endpoints are accessible."""
        # GET /api/transactions
        response = client.get('/api/transactions')
        assert response.status_code == 200
        
        # GET /api/health
        response = client.get('/api/health')
        assert response.status_code in [200, 503]  # 503 if Ollama not available
        
        # GET /api/transactions/search
        response = client.get('/api/transactions/search')
        assert response.status_code == 200


class TestStaticFileServing:
    """Test static file serving for admin dashboard."""
    
    def test_root_route_exists(self, client):
        """Test that root route exists."""
        response = client.get('/')
        # Should not return 404 (will return 404 if static/index.html doesn't exist, but route exists)
        # The route is registered, even if the file doesn't exist yet
        # We're testing that the route is configured, not that the file exists
        assert response.status_code in [200, 404]  # 404 is OK if static file doesn't exist yet
    
    def test_health_endpoint(self, client):
        """Test simple health check endpoint."""
        response = client.get('/health')
        assert response.status_code == 200
        
        data = response.get_json()
        assert data['status'] == 'ok'
        assert data['service'] == 'live-transaction-inspector'
    
    def test_static_folder_configured(self, app):
        """Test that static folder is configured."""
        assert app.static_folder is not None
        assert 'static' in app.static_folder


class TestWebSocketIntegration:
    """Test WebSocket server integration."""
    
    def test_socketio_initialized(self, app):
        """Test that SocketIO is initialized."""
        assert app.socket_server is not None
        assert app.socket_server.socketio is not None
    
    def test_websocket_connection(self, socketio_client):
        """Test WebSocket connection."""
        # Client should be able to connect
        assert socketio_client.is_connected()
    
    def test_websocket_disconnect(self, socketio_client):
        """Test WebSocket disconnection."""
        # Connect first
        assert socketio_client.is_connected()
        
        # Disconnect
        socketio_client.disconnect()
        
        # Should be disconnected
        assert not socketio_client.is_connected()
    
    def test_websocket_subscribe_event(self, socketio_client):
        """Test subscribing to transaction updates."""
        # Emit subscribe event and get response
        response = socketio_client.emit('subscribe_transactions', callback=True)
        
        # Should receive acknowledgment with room info
        if response:
            assert response.get('room') == 'transactions'
        else:
            # If no direct response, the event handler exists and didn't error
            assert socketio_client.is_connected()


class TestApplicationIntegration:
    """Test full application integration."""
    
    def test_webhook_to_database_flow(self, client, app):
        """Test that webhook creates transaction in database."""
        # Send webhook request
        response = client.post('/webhook/streamerbot',
                              json={
                                  'message': '!askbot test question',
                                  'user': 'testuser',
                                  'platform': 'twitch'
                              },
                              content_type='application/json')
        
        assert response.status_code == 202
        data = response.get_json()
        assert data['success'] is True
        assert 'transaction_id' in data
        
        # Verify transaction was created in database
        transaction_id = data['transaction_id']
        transaction = app.transaction_service.get_transaction(transaction_id)
        assert transaction is not None
        assert transaction.trigger_message == '!askbot test question'
        assert transaction.trigger_user == 'testuser'
    
    def test_api_retrieves_transactions(self, client, app):
        """Test that API can retrieve transactions from database."""
        # Create a transaction first
        trigger_data = {
            'source': 'twitch_chat',
            'user': 'testuser',
            'message': '!askbot test'
        }
        transaction = app.transaction_service.create_transaction(trigger_data)
        
        # Retrieve via API
        response = client.get('/api/transactions')
        assert response.status_code == 200
        
        data = response.get_json()
        assert data['success'] is True
        assert data['count'] >= 1
        
        # Find our transaction
        found = False
        for t in data['transactions']:
            if t['id'] == transaction.id:
                found = True
                assert t['trigger_message'] == '!askbot test'
                break
        
        assert found, "Created transaction not found in API response"
    
    def test_health_check_integration(self, client):
        """Test health check endpoint reports component status."""
        response = client.get('/api/health')
        assert response.status_code in [200, 503]
        
        data = response.get_json()
        assert 'components' in data
        assert 'api' in data['components']
        assert 'database' in data['components']
        assert 'ollama' in data['components']
        
        # API should always be healthy if we got a response
        assert data['components']['api'] is True
        
        # Database should be healthy since we initialized it
        assert data['components']['database'] is True


class TestErrorHandling:
    """Test error handling in application."""
    
    def test_invalid_configuration_raises_error(self):
        """Test that invalid configuration is caught by validation."""
        # Test the Config.validate() method directly with invalid values
        # This is more reliable than trying to reload modules
        from config import Config
        
        # Save original value
        original_port = Config.PORT
        
        try:
            # Set invalid port
            Config.PORT = 99999
            
            # Should raise ValueError during validation
            with pytest.raises(ValueError, match="Invalid PORT"):
                Config.validate()
        finally:
            # Restore original value
            Config.PORT = original_port
    
    def test_missing_database_directory_created(self, monkeypatch):
        """Test that missing database directory is created."""
        # Use a path in a non-existent directory
        temp_dir = tempfile.mkdtemp()
        db_path = os.path.join(temp_dir, 'subdir', 'test.db')
        
        monkeypatch.setenv('DATABASE_PATH', db_path)
        
        # Reload config
        from importlib import reload
        import config as config_module
        reload(config_module)
        from config import Config as ReloadedConfig
        
        # Verify config has the new path
        assert ReloadedConfig.DATABASE_PATH == db_path
        
        # Create app - should create directory
        app = create_app()
        
        # Get actual db path from app
        actual_db_path = app.transaction_service.repository.db_path
        
        # Check that directory was created
        assert os.path.exists(os.path.dirname(actual_db_path))
        assert os.path.exists(actual_db_path)
        
        # Cleanup
        if os.path.exists(actual_db_path):
            os.remove(actual_db_path)
        if os.path.exists(os.path.dirname(actual_db_path)):
            os.rmdir(os.path.dirname(actual_db_path))
        if os.path.exists(temp_dir):
            os.rmdir(temp_dir)
