"""
Ollama API client for communicating with the Ollama AI service.
Handles prompt generation, retry logic, and error handling.
"""
import time
import logging
import requests
from typing import Dict, Optional
from config import Config

logger = logging.getLogger(__name__)


class OllamaClient:
    """
    HTTP client for communicating with Ollama API.
    
    Implements retry logic with exponential backoff and timeout handling
    for robust communication with the AI service.
    """
    
    def __init__(self, api_url: Optional[str] = None, model: Optional[str] = None,
                 timeout: Optional[int] = None, max_retries: Optional[int] = None):
        """
        Initialize Ollama client with configuration.
        
        Args:
            api_url: Ollama API endpoint URL (defaults to Config.OLLAMA_API_URL)
            model: Model name to use (defaults to Config.OLLAMA_MODEL)
            timeout: Request timeout in seconds (defaults to Config.OLLAMA_TIMEOUT)
            max_retries: Maximum retry attempts (defaults to Config.OLLAMA_MAX_RETRIES)
        """
        self.api_url = api_url or Config.OLLAMA_API_URL
        self.model = model or Config.OLLAMA_MODEL
        self.timeout = timeout or Config.OLLAMA_TIMEOUT
        self.max_retries = max_retries or Config.OLLAMA_MAX_RETRIES
        
    def generate(self, prompt: str, model: Optional[str] = None) -> Dict:
        """
        Send prompt to Ollama and return response.
        
        Implements retry logic with exponential backoff (3 attempts by default).
        Each retry waits exponentially longer: 1s, 2s, 4s, etc.
        
        Args:
            prompt: The complete prompt text to send to Ollama
            model: Optional model override (uses instance model if not provided)
            
        Returns:
            Dict with keys:
                - response: AI generated response text
                - model: Model name used
                - total_duration: Processing time in nanoseconds
                - done: Boolean indicating completion
                
        Raises:
            requests.exceptions.Timeout: If request exceeds timeout
            requests.exceptions.RequestException: For other HTTP errors
            ValueError: If prompt is empty or response is invalid
        """
        if not prompt or not prompt.strip():
            logger.error("Attempted to generate with empty prompt")
            raise ValueError("Prompt cannot be empty")
        
        model_name = model or self.model
        endpoint = f"{self.api_url}/api/generate"
        
        payload = {
            "model": model_name,
            "prompt": prompt,
            "stream": False
        }
        
        logger.info(f"Sending prompt to Ollama (model: {model_name}, length: {len(prompt)})")
        
        last_exception = None
        
        for attempt in range(self.max_retries):
            try:
                logger.debug(f"Ollama API call attempt {attempt + 1}/{self.max_retries}")
                response = requests.post(
                    endpoint,
                    json=payload,
                    timeout=self.timeout
                )
                response.raise_for_status()
                
                result = response.json()
                
                # Validate response structure
                if 'response' not in result:
                    logger.error("Invalid response from Ollama: missing 'response' field")
                    raise ValueError("Invalid response from Ollama: missing 'response' field")
                
                logger.info(f"Ollama response received successfully (response length: {len(result.get('response', ''))})")
                return result
                
            except requests.exceptions.Timeout as e:
                last_exception = e
                logger.warning(f"Ollama API timeout on attempt {attempt + 1}/{self.max_retries}: {e}")
                if attempt < self.max_retries - 1:
                    # Exponential backoff: 2^attempt seconds
                    wait_time = 2 ** attempt
                    logger.info(f"Retrying in {wait_time} seconds...")
                    time.sleep(wait_time)
                    continue
                logger.error(f"Ollama API timeout after {self.max_retries} attempts")
                raise
                
            except requests.exceptions.RequestException as e:
                last_exception = e
                logger.warning(f"Ollama API request failed on attempt {attempt + 1}/{self.max_retries}: {e}")
                if attempt < self.max_retries - 1:
                    # Exponential backoff: 2^attempt seconds
                    wait_time = 2 ** attempt
                    logger.info(f"Retrying in {wait_time} seconds...")
                    time.sleep(wait_time)
                    continue
                logger.error(f"Ollama API request failed after {self.max_retries} attempts: {e}")
                raise
        
        # If we exhausted all retries, raise the last exception
        if last_exception:
            raise last_exception
    
    def health_check(self) -> bool:
        """
        Check if Ollama service is available and responding.
        
        Returns:
            True if service is healthy, False otherwise
        """
        try:
            logger.debug(f"Performing Ollama health check at {self.api_url}")
            endpoint = f"{self.api_url}/api/tags"
            response = requests.get(endpoint, timeout=5)
            is_healthy = response.status_code == 200
            if is_healthy:
                logger.debug("Ollama health check passed")
            else:
                logger.warning(f"Ollama health check failed with status {response.status_code}")
            return is_healthy
        except requests.exceptions.RequestException as e:
            logger.warning(f"Ollama health check failed: {e}")
            return False
