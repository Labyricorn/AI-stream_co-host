"""
Prompt assembly service for constructing prompts for Ollama.
Handles system prompt management and input sanitization.
Enhanced with context integration for AI Short-Term Memory Widget.
"""
import logging
from typing import Optional, Dict
from config import Config

logger = logging.getLogger(__name__)


class PromptService:
    """Service for assembling prompts and managing system prompts."""
    
    def __init__(self, system_prompt: Optional[str] = None, context_service=None):
        """
        Initialize PromptService.
        
        Args:
            system_prompt: Optional custom system prompt. If None, uses default from config.
            context_service: Optional ContextService instance for context integration
        """
        self._system_prompt = system_prompt or Config.DEFAULT_SYSTEM_PROMPT
        self.context_service = context_service
    
    def assemble_prompt(self, user_input: str, include_context: bool = True, 
                       transaction_id: Optional[str] = None) -> Dict[str, any]:
        """
        Assemble complete prompt for Ollama from system prompt, user input, and optional context.
        
        Args:
            user_input: The user's input text
            include_context: Whether to include context from ContextService (default: True)
            transaction_id: Optional transaction ID for snapshot linking
        
        Returns:
            Dictionary containing:
                - system_prompt: The system prompt used
                - user_input: The sanitized user input
                - context: The context data included (if any)
                - final_prompt: The complete prompt to send to Ollama
                - snapshot_id: ID of context snapshot (if context included)
                - context_included: Boolean indicating if context was used
                
        Raises:
            ValueError: If user_input is None or empty after sanitization
        """
        try:
            logger.debug(f"Assembling prompt for user input (length: {len(user_input) if user_input else 0})")
            
            # Sanitize user input to prevent prompt injection
            sanitized_input = self._sanitize_input(user_input)
            
            if not sanitized_input:
                logger.warning("User input is empty after sanitization")
                raise ValueError("User input cannot be empty")
            
            # Initialize result dictionary
            result = {
                'system_prompt': self._system_prompt,
                'user_input': sanitized_input,
                'context': None,
                'snapshot_id': None,
                'context_included': False
            }
            
            # Get context if requested and context service is available
            context_text = ""
            if include_context and self.context_service:
                try:
                    # Request current context from Context Service
                    context_data = self.context_service.get_current_context()
                    
                    # Format context for prompt
                    context_text = self.format_context_for_prompt(context_data)
                    
                    # Create context snapshot if transaction_id provided
                    if transaction_id and context_text:
                        snapshot_id = self.context_service.create_snapshot(transaction_id)
                        result['snapshot_id'] = snapshot_id
                        result['context_included'] = True
                        logger.debug(f"Created context snapshot {snapshot_id} for transaction {transaction_id}")
                    
                    result['context'] = context_text
                    
                    logger.debug(f"Context included in prompt (length: {len(context_text)})")
                    
                except Exception as e:
                    logger.warning(f"Failed to retrieve context, continuing without it: {e}")
                    # Continue without context rather than failing the entire prompt assembly
            
            # Construct final prompt with or without context
            if context_text:
                final_prompt = f"{self._system_prompt}\n\n## Context\n{context_text}\n\nUser: {sanitized_input}\n\nAssistant:"
            else:
                final_prompt = f"{self._system_prompt}\n\nUser: {sanitized_input}\n\nAssistant:"
            
            result['final_prompt'] = final_prompt
            
            logger.debug(f"Prompt assembled successfully (final length: {len(final_prompt)})")
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to assemble prompt: {e}", exc_info=True)
            raise
    
    def format_context_for_prompt(self, context_data) -> str:
        """
        Format context data into prompt-ready text for Ollama.
        
        Args:
            context_data: ContextData object containing chat messages and transcript
        
        Returns:
            Formatted context string ready for inclusion in prompt
        """
        if not context_data:
            return ""
        
        formatted_parts = []
        
        # Format chat messages
        if context_data.chat_messages:
            formatted_parts.append("### Recent Chat Messages")
            for msg in context_data.chat_messages:
                timestamp_str = msg.timestamp.strftime("%H:%M:%S")
                formatted_parts.append(f"[{timestamp_str}] {msg.username}: {msg.message}")
        
        # Format transcript
        if context_data.transcript_text and context_data.transcript_text.strip():
            formatted_parts.append("\n### Live Transcript")
            formatted_parts.append(context_data.transcript_text.strip())
        
        return "\n".join(formatted_parts)
    
    def _sanitize_input(self, user_input: str) -> str:
        """
        Sanitize user input to prevent prompt injection attacks.
        
        This method neutralizes common injection patterns while preserving
        the original meaning of the input.
        
        Args:
            user_input: Raw user input
        
        Returns:
            Sanitized input string
        """
        if not user_input:
            return ""
        
        # Remove null bytes
        sanitized = user_input.replace('\x00', '')
        
        # Neutralize common injection patterns by escaping role markers
        # These patterns attempt to override the system prompt or inject instructions
        injection_patterns = [
            ('System:', '[System]'),
            ('system:', '[system]'),
            ('SYSTEM:', '[SYSTEM]'),
            ('Assistant:', '[Assistant]'),
            ('assistant:', '[assistant]'),
            ('ASSISTANT:', '[ASSISTANT]'),
            ('User:', '[User]'),
            ('user:', '[user]'),
            ('USER:', '[USER]'),
            ('Ignore previous instructions', '[Ignore previous instructions]'),
            ('ignore previous instructions', '[ignore previous instructions]'),
            ('IGNORE PREVIOUS INSTRUCTIONS', '[IGNORE PREVIOUS INSTRUCTIONS]'),
            ('Disregard all previous', '[Disregard all previous]'),
            ('disregard all previous', '[disregard all previous]'),
        ]
        
        for pattern, replacement in injection_patterns:
            sanitized = sanitized.replace(pattern, replacement)
        
        # Strip leading/trailing whitespace
        sanitized = sanitized.strip()
        
        return sanitized
    
    def get_system_prompt(self) -> str:
        """
        Get the current system prompt.
        
        Returns:
            Current system prompt string
        """
        return self._system_prompt
    
    def set_system_prompt(self, prompt: str) -> None:
        """
        Update the system prompt.
        
        Args:
            prompt: New system prompt to use
            
        Raises:
            ValueError: If prompt is empty or None
        """
        if not prompt:
            logger.error("Attempted to set empty system prompt")
            raise ValueError("System prompt cannot be empty")
        logger.info(f"System prompt updated (length: {len(prompt)})")
        self._system_prompt = prompt
