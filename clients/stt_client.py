"""
Speech-to-Text (STT) Service client for receiving transcript data.
Handles connection management, health checks, and automatic reconnection.
"""
import time
import logging
import requests
from typing import Dict, Optional, Callable
from datetime import datetime
from config import Config

logger = logging.getLogger(__name__)


class STTClient:
    """
    HTTP client for communicating with Speech-to-Text service.
    
    Implements connection management, health checks, and automatic
    reconnection with exponential backoff for robust transcript ingestion.
    """
    
    def __init__(self, 
                 service_url: Optional[str] = None,
                 reconnect_delay_ms: Optional[int] = None,
                 max_reconnect_attempts: Optional[int] = None,
                 on_transcript_callback: Optional[Callable] = None):
        """
        Initialize STT client with configuration.
        
        Args:
            service_url: STT service endpoint URL (defaults to Config.STT_SERVICE_URL)
            reconnect_delay_ms: Initial reconnection delay in milliseconds
            max_reconnect_attempts: Maximum reconnection attempts
            on_transcript_callback: Callback function for transcript segments
        """
        self.service_url = service_url or getattr(Config, 'STT_SERVICE_URL', None)
        self.reconnect_delay_ms = reconnect_delay_ms or getattr(Config, 'STT_RECONNECT_DELAY_MS', 5000)
        self.max_reconnect_attempts = max_reconnect_attempts or getattr(Config, 'STT_MAX_RECONNECT_ATTEMPTS', 10)
        self.on_transcript_callback = on_transcript_callback
        
        self._is_listening = False
        self._reconnect_count = 0
        self._last_connection_time = None
        self._last_error = None
        
        logger.info(f"STT Client initialized (service_url: {self.service_url})")
    
    def start_listening(self) -> None:
        """
        Begin receiving transcript data from STT service.
        
        This method marks the client as active. In a webhook-based architecture,
        the actual transcript data is received via POST requests to the API endpoint.
        This method primarily serves to track connection state and perform health checks.
        """
        if not self.service_url:
            logger.warning("STT service URL not configured. Client will not connect.")
            self._is_listening = False
            return
        
        try:
            logger.info("Starting STT client listening...")
            
            # Perform initial health check
            if self.health_check():
                self._is_listening = True
                self._last_connection_time = datetime.now()
                self._reconnect_count = 0
                self._last_error = None
                logger.info("STT client started successfully")
            else:
                logger.warning("STT service health check failed. Will attempt reconnection.")
                self._is_listening = False
                self._attempt_reconnection()
                
        except Exception as e:
            logger.error(f"Failed to start STT client: {e}", exc_info=True)
            self._is_listening = False
            self._last_error = str(e)
            raise
    
    def stop_listening(self) -> None:
        """
        Stop receiving transcript data.
        
        Marks the client as inactive and resets connection state.
        """
        logger.info("Stopping STT client...")
        self._is_listening = False
        self._reconnect_count = 0
        logger.info("STT client stopped")
    
    def health_check(self) -> bool:
        """
        Check if STT service is available and responding.
        
        Returns:
            True if service is healthy, False otherwise
        """
        if not self.service_url:
            logger.debug("STT service URL not configured")
            return False
        
        try:
            logger.debug(f"Performing STT health check at {self.service_url}")
            
            # Try to reach the service with a simple GET request
            # Most STT services have a health or status endpoint
            health_endpoint = f"{self.service_url}/health"
            response = requests.get(health_endpoint, timeout=5)
            
            is_healthy = response.status_code == 200
            
            if is_healthy:
                logger.debug("STT health check passed")
                self._last_error = None
            else:
                logger.warning(f"STT health check failed with status {response.status_code}")
                self._last_error = f"Health check returned status {response.status_code}"
            
            return is_healthy
            
        except requests.exceptions.Timeout:
            logger.warning("STT health check timed out")
            self._last_error = "Health check timeout"
            return False
            
        except requests.exceptions.ConnectionError as e:
            logger.warning(f"STT health check connection error: {e}")
            self._last_error = f"Connection error: {e}"
            return False
            
        except requests.exceptions.RequestException as e:
            logger.warning(f"STT health check failed: {e}")
            self._last_error = f"Request error: {e}"
            return False
    
    def get_status(self) -> Dict:
        """
        Get current connection status and metadata.
        
        Returns:
            Dict with status information including:
                - is_listening: Boolean indicating if client is active
                - service_url: Configured service URL
                - last_connection_time: ISO timestamp of last successful connection
                - reconnect_count: Number of reconnection attempts
                - last_error: Last error message (if any)
                - is_healthy: Current health check result
        """
        is_healthy = self.health_check() if self._is_listening else False
        
        status = {
            'is_listening': self._is_listening,
            'service_url': self.service_url,
            'last_connection_time': self._last_connection_time.isoformat() if self._last_connection_time else None,
            'reconnect_count': self._reconnect_count,
            'last_error': self._last_error,
            'is_healthy': is_healthy,
            'max_reconnect_attempts': self.max_reconnect_attempts
        }
        
        logger.debug(f"STT status: listening={self._is_listening}, healthy={is_healthy}")
        return status
    
    def process_transcript_segment(self, segment_data: Dict) -> None:
        """
        Process incoming transcript segment and forward to callback.
        
        This method is called when transcript data is received via webhook.
        It validates the data and forwards it to the registered callback.
        
        Args:
            segment_data: Dict containing transcript segment data with keys:
                - text: Transcript text
                - timestamp: ISO timestamp
                - confidence: Optional confidence score (0.0-1.0)
                - speaker: Optional speaker identification
        
        Raises:
            ValueError: If segment data is invalid
        """
        if not self._is_listening:
            logger.warning("Received transcript segment while not listening. Ignoring.")
            return
        
        # Validate required fields
        if 'text' not in segment_data:
            raise ValueError("Transcript segment missing required 'text' field")
        
        if 'timestamp' not in segment_data:
            raise ValueError("Transcript segment missing required 'timestamp' field")
        
        logger.debug(f"Processing transcript segment: {segment_data.get('text', '')[:50]}...")
        
        # Forward to callback if registered
        if self.on_transcript_callback:
            try:
                self.on_transcript_callback(segment_data)
                logger.debug("Transcript segment forwarded to callback")
            except Exception as e:
                logger.error(f"Error in transcript callback: {e}", exc_info=True)
                raise
        else:
            logger.warning("No transcript callback registered. Segment not forwarded.")
    
    def _attempt_reconnection(self) -> None:
        """
        Attempt to reconnect to STT service with exponential backoff.
        
        This method implements automatic reconnection logic with exponential
        backoff delays. It will attempt reconnection up to max_reconnect_attempts.
        """
        if not self.service_url:
            logger.debug("STT service URL not configured. Skipping reconnection.")
            return
        
        if self._reconnect_count >= self.max_reconnect_attempts:
            logger.error(f"Max reconnection attempts ({self.max_reconnect_attempts}) reached. Giving up.")
            self._is_listening = False
            return
        
        self._reconnect_count += 1
        
        # Calculate exponential backoff delay: base_delay * 2^(attempt - 1)
        # Convert from milliseconds to seconds
        delay_seconds = (self.reconnect_delay_ms / 1000.0) * (2 ** (self._reconnect_count - 1))
        
        logger.info(f"Attempting reconnection {self._reconnect_count}/{self.max_reconnect_attempts} "
                   f"in {delay_seconds:.1f} seconds...")
        
        time.sleep(delay_seconds)
        
        # Attempt health check
        if self.health_check():
            logger.info("Reconnection successful")
            self._is_listening = True
            self._last_connection_time = datetime.now()
            self._reconnect_count = 0
            self._last_error = None
        else:
            logger.warning(f"Reconnection attempt {self._reconnect_count} failed")
            # Recursively attempt next reconnection
            self._attempt_reconnection()
    
    def handle_connection_error(self, error: Exception) -> None:
        """
        Handle connection errors gracefully and attempt reconnection.
        
        Args:
            error: Exception that occurred during connection
        """
        logger.error(f"STT connection error: {error}", exc_info=True)
        self._last_error = str(error)
        self._is_listening = False
        
        # Attempt automatic reconnection
        logger.info("Initiating automatic reconnection...")
        self._attempt_reconnection()
