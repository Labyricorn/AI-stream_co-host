"""
Property-based tests for command parsing in transaction service.
Tests command recognition, parsing, and validation.
"""
import pytest
from hypothesis import given, strategies as st, settings
from services.transaction_service import TransactionService
from config import Config


class TestCommandParsing:
    """Property-based tests for command parsing."""
    
    @given(
        query_text=st.text(min_size=1).filter(lambda x: x.strip() != '')
    )
    @settings(max_examples=100)
    def test_command_parsing_separation(self, query_text):
        """
        **Feature: live-transaction-inspector, Property 6: Command parsing separation**
        **Validates: Requirements 2.3, 9.2**
        
        For any chat message starting with a registered command prefix,
        the system should parse and store the command name and query text
        as separate fields.
        """
        service = TransactionService()
        
        # Construct a valid command message
        message = f"{Config.COMMAND_PREFIX} {query_text}"
        
        # Parse the command
        parsed = service._parse_command(message)
        
        # Should successfully parse
        assert parsed is not None, f"Failed to parse valid command: {message}"
        
        # Should have both command and query fields
        assert 'command' in parsed, "Parsed result missing 'command' field"
        assert 'query' in parsed, "Parsed result missing 'query' field"
        
        # Command should match the prefix
        assert parsed['command'] == Config.COMMAND_PREFIX, \
            f"Command mismatch: expected {Config.COMMAND_PREFIX}, got {parsed['command']}"
        
        # Query should match the input text (after stripping)
        assert parsed['query'] == query_text.strip(), \
            f"Query mismatch: expected '{query_text.strip()}', got '{parsed['query']}'"
        
        # Command and query should be separate (not the same)
        assert parsed['command'] != parsed['query'], \
            "Command and query should be stored separately"
    
    @given(
        prefix=st.text(min_size=1).filter(lambda x: x.strip() != '' and x != Config.COMMAND_PREFIX),
        query_text=st.text(min_size=1).filter(lambda x: x.strip() != '')
    )
    @settings(max_examples=100)
    def test_command_trigger_recognition(self, prefix, query_text):
        """
        **Feature: live-transaction-inspector, Property 20: Command trigger recognition**
        **Validates: Requirements 9.1**
        
        For any chat message starting with a registered command prefix,
        the system should create a transaction and parse it as an AI trigger.
        """
        service = TransactionService()
        
        # Test with registered command prefix - should parse
        valid_message = f"{Config.COMMAND_PREFIX} {query_text}"
        parsed_valid = service._parse_command(valid_message)
        assert parsed_valid is not None, \
            f"Registered command prefix should be recognized: {valid_message}"
        
        # Test with unregistered prefix - should not parse
        invalid_message = f"{prefix} {query_text}"
        parsed_invalid = service._parse_command(invalid_message)
        assert parsed_invalid is None, \
            f"Unregistered command prefix should not be recognized: {invalid_message}"
    
    @given(
        invalid_command=st.one_of(
            st.just(Config.COMMAND_PREFIX),  # Command without query
            st.text().filter(lambda x: not x.strip().startswith(Config.COMMAND_PREFIX)),  # No prefix
            st.just(""),  # Empty string
            st.just("   "),  # Whitespace only
        )
    )
    @settings(max_examples=100)
    def test_invalid_command_rejection(self, invalid_command):
        """
        **Feature: live-transaction-inspector, Property 21: Invalid command rejection**
        **Validates: Requirements 9.3**
        
        For any chat message with an unregistered command prefix or invalid format,
        the system should log the event but not create a transaction or trigger AI processing.
        """
        service = TransactionService()
        
        # Parse the invalid command
        parsed = service._parse_command(invalid_command)
        
        # Should return None for invalid commands
        assert parsed is None, \
            f"Invalid command should be rejected: '{invalid_command}'"
