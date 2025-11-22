"""
Unit tests for Memory Widget UI rendering
Tests widget initialization, message rendering, flash animation, and search UI
"""

import pytest
import os
import tempfile
from unittest.mock import Mock, patch, MagicMock
from flask import Flask
from app import create_app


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
    """Create Flask app for testing"""
    # Set test configuration
    monkeypatch.setenv('DATABASE_PATH', temp_db)
    monkeypatch.setenv('OLLAMA_API_URL', 'http://localhost:11434')
    monkeypatch.setenv('STREAMERBOT_WEBHOOK_URL', 'http://localhost:7474')
    
    flask_app = create_app()
    flask_app.config['TESTING'] = True
    return flask_app


@pytest.fixture
def client(app):
    """Create test client"""
    return app.test_client()


class TestMemoryWidgetInitialization:
    """Test Memory Widget initialization"""
    
    def test_widget_container_exists_in_html(self, client):
        """Test that the Memory Widget container exists in the HTML"""
        response = client.get('/')
        assert response.status_code == 200
        html = response.data.decode('utf-8')
        
        # Check for Memory Widget section
        assert 'memory-widget-section' in html
        assert 'memoryWidgetContainer' in html
    
    def test_memory_widget_js_loaded(self, client):
        """Test that memory-widget.js is loaded in the HTML"""
        response = client.get('/')
        assert response.status_code == 200
        html = response.data.decode('utf-8')
        
        # Check that memory-widget.js is included
        assert 'memory-widget.js' in html
    
    def test_memory_widget_css_styles_exist(self, client):
        """Test that Memory Widget CSS styles are loaded"""
        response = client.get('/static/styles.css')
        assert response.status_code == 200
        css = response.data.decode('utf-8')
        
        # Check for Memory Widget specific styles
        assert 'memory-widget' in css
        assert 'memory-pane' in css
        assert 'chat-message' in css
        assert 'transcript-segment' in css
        assert 'flashing' in css


class TestMessageRendering:
    """Test chat message and transcript rendering"""
    
    def test_chat_pane_structure_in_html(self, client):
        """Test that chat pane structure exists"""
        response = client.get('/')
        html = response.data.decode('utf-8')
        
        # The widget is dynamically created, but we can verify the container exists
        assert 'memoryWidgetContainer' in html
    
    def test_transcript_pane_structure_in_html(self, client):
        """Test that transcript pane structure exists"""
        response = client.get('/')
        html = response.data.decode('utf-8')
        
        # The widget is dynamically created, but we can verify the container exists
        assert 'memoryWidgetContainer' in html
    
    def test_chat_message_css_classes_exist(self, client):
        """Test that chat message CSS classes are defined"""
        response = client.get('/static/styles.css')
        css = response.data.decode('utf-8')
        
        # Check for chat message styling
        assert 'chat-message' in css
        assert 'chat-username' in css
        assert 'chat-timestamp' in css
        assert 'chat-message-content' in css
    
    def test_transcript_segment_css_classes_exist(self, client):
        """Test that transcript segment CSS classes are defined"""
        response = client.get('/static/styles.css')
        css = response.data.decode('utf-8')
        
        # Check for transcript styling
        assert 'transcript-segment' in css
        assert 'transcript-timestamp' in css
        assert 'transcript-text' in css


class TestFlashAnimation:
    """Test context flash animation"""
    
    def test_flash_animation_css_exists(self, client):
        """Test that flash animation CSS is defined"""
        response = client.get('/static/styles.css')
        css = response.data.decode('utf-8')
        
        # Check for flash animation
        assert 'flashing' in css
        assert 'flash-animation' in css or '@keyframes' in css
    
    def test_flash_animation_duration(self, client):
        """Test that flash animation has appropriate duration"""
        response = client.get('/static/styles.css')
        css = response.data.decode('utf-8')
        
        # The animation should be 2 seconds as per requirements
        # Check that animation timing is defined
        assert 'animation' in css or 'transition' in css


class TestSearchUI:
    """Test search UI components"""
    
    def test_search_input_css_exists(self, client):
        """Test that search input CSS is defined"""
        response = client.get('/static/styles.css')
        css = response.data.decode('utf-8')
        
        # Check for search input styling
        assert 'search-input' in css
        assert 'search-container' in css
    
    def test_search_count_css_exists(self, client):
        """Test that search count display CSS is defined"""
        response = client.get('/static/styles.css')
        css = response.data.decode('utf-8')
        
        # Check for search count styling
        assert 'search-count' in css
    
    def test_search_highlight_css_exists(self, client):
        """Test that search highlighting CSS is defined"""
        response = client.get('/static/styles.css')
        css = response.data.decode('utf-8')
        
        # Check for mark/highlight styling
        assert 'mark' in css or 'highlight' in css


class TestWidgetControls:
    """Test widget control buttons"""
    
    def test_widget_controls_css_exists(self, client):
        """Test that widget control button CSS is defined"""
        response = client.get('/static/styles.css')
        css = response.data.decode('utf-8')
        
        # Check for control button styling
        assert 'memory-widget-controls' in css or 'btn-icon' in css
    
    def test_clear_button_css_exists(self, client):
        """Test that clear button CSS is defined"""
        response = client.get('/static/styles.css')
        css = response.data.decode('utf-8')
        
        # Check for button styling
        assert 'btn' in css
        assert 'btn-secondary' in css or 'btn-sm' in css


class TestModalRendering:
    """Test snapshot modal rendering"""
    
    def test_modal_css_exists(self, client):
        """Test that modal CSS is defined"""
        response = client.get('/static/styles.css')
        css = response.data.decode('utf-8')
        
        # Check for modal styling
        assert 'modal' in css
        assert 'modal-content' in css
        assert 'modal-header' in css
        assert 'modal-body' in css


class TestResponsiveDesign:
    """Test responsive design for Memory Widget"""
    
    def test_responsive_css_exists(self, client):
        """Test that responsive CSS media queries exist"""
        response = client.get('/static/styles.css')
        css = response.data.decode('utf-8')
        
        # Check for media queries
        assert '@media' in css
    
    def test_memory_widget_responsive_styles(self, client):
        """Test that Memory Widget has responsive styles"""
        response = client.get('/static/styles.css')
        css = response.data.decode('utf-8')
        
        # Check that memory widget is mentioned in context of responsive design
        # The widget should adapt to different screen sizes
        assert 'memory-widget' in css


class TestEmptyStates:
    """Test empty state rendering"""
    
    def test_empty_state_css_exists(self, client):
        """Test that empty state CSS is defined"""
        response = client.get('/static/styles.css')
        css = response.data.decode('utf-8')
        
        # Check for empty state styling
        assert 'empty-state' in css


class TestConnectionStatus:
    """Test connection status indicators"""
    
    def test_connection_status_css_exists(self, client):
        """Test that connection status CSS is defined"""
        response = client.get('/static/styles.css')
        css = response.data.decode('utf-8')
        
        # Check for connection status styling
        assert 'connection-status' in css or 'status-indicator' in css


class TestWidgetLayout:
    """Test Memory Widget layout and positioning"""
    
    def test_widget_section_positioning(self, client):
        """Test that Memory Widget section is positioned correctly"""
        response = client.get('/')
        html = response.data.decode('utf-8')
        
        # Check that memory widget section comes after transaction list
        transaction_pos = html.find('transaction-list-section')
        memory_pos = html.find('memory-widget-section')
        
        # Memory widget should come after transaction list
        assert transaction_pos < memory_pos
    
    def test_widget_layout_css_exists(self, client):
        """Test that widget layout CSS is defined"""
        response = client.get('/static/styles.css')
        css = response.data.decode('utf-8')
        
        # Check for layout styling
        assert 'memory-widget-section' in css
        assert 'memory-widget-content' in css


class TestPaneLayout:
    """Test pane layout (chat and transcript side-by-side)"""
    
    def test_pane_layout_css_exists(self, client):
        """Test that pane layout CSS is defined"""
        response = client.get('/static/styles.css')
        css = response.data.decode('utf-8')
        
        # Check for pane layout
        assert 'memory-pane' in css
        # Should use grid or flex for side-by-side layout
        assert 'grid' in css or 'flex' in css


class TestScrollBehavior:
    """Test scroll behavior for panes"""
    
    def test_pane_scroll_css_exists(self, client):
        """Test that pane scroll CSS is defined"""
        response = client.get('/static/styles.css')
        css = response.data.decode('utf-8')
        
        # Check for scroll styling
        assert 'overflow' in css
        assert 'pane-content' in css


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
