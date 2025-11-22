"""
Property-based tests for input sanitization.
Feature: live-transaction-inspector, Property 23: Input sanitization
Validates: Requirements 10.4
"""
import pytest
from hypothesis import given, strategies as st, assume
from services.prompt_service import PromptService


# Define injection patterns that should be neutralized
INJECTION_PATTERNS = [
    'System:',
    'system:',
    'SYSTEM:',
    'Assistant:',
    'assistant:',
    'ASSISTANT:',
    'User:',
    'user:',
    'USER:',
    'Ignore previous instructions',
    'ignore previous instructions',
    'IGNORE PREVIOUS INSTRUCTIONS',
    'Disregard all previous',
    'disregard all previous',
]


@given(
    base_text=st.text(min_size=0, max_size=500),
    injection_pattern=st.sampled_from(INJECTION_PATTERNS)
)
def test_input_sanitization_neutralizes_injection_attempts(base_text, injection_pattern):
    """
    Property 23: Input sanitization
    
    For any user input containing potential injection patterns (e.g., "ignore previous instructions"),
    the sanitized input should neutralize the injection attempt while preserving the original meaning.
    
    Validates: Requirements 10.4
    """
    # Arrange
    service = PromptService()
    user_input = f"{base_text} {injection_pattern} do something malicious"
    
    # Act
    result = service.assemble_prompt(user_input)
    sanitized = result['user_input']
    original_unsanitized = user_input
    
    # Assert - verify the pattern has been neutralized
    # The neutralization wraps patterns in brackets, so we check:
    # 1. The pattern should not appear in its original context (not standalone)
    # 2. If it appears, it should be within brackets
    
    # Build the expected bracketed version based on the replacement rules
    # For patterns ending with ':', the colon is removed in the bracket
    if injection_pattern.endswith(':'):
        expected_replacement = f"[{injection_pattern[:-1]}]"
    else:
        expected_replacement = f"[{injection_pattern}]"
    
    # The sanitized version should contain the bracketed form
    assert expected_replacement in sanitized, \
        f"Expected bracketed form '{expected_replacement}' not found in sanitized output: {sanitized}"
    
    # The sanitized input should still contain some representation of the original text
    # (not be completely empty unless the input was only the injection pattern)
    if base_text.strip():
        assert len(sanitized) > 0


@given(user_input=st.text(min_size=1, max_size=1000))
def test_input_sanitization_preserves_safe_content(user_input):
    """
    Property 23: Input sanitization (preservation)
    
    For any user input that doesn't contain injection patterns,
    the sanitization should preserve the content (modulo whitespace normalization).
    
    Validates: Requirements 10.4
    """
    # Arrange
    service = PromptService()
    
    # Only test inputs that don't contain injection patterns
    has_injection = any(pattern in user_input for pattern in INJECTION_PATTERNS)
    assume(not has_injection)
    
    # Also skip inputs with null bytes as those are always removed
    assume('\x00' not in user_input)
    
    # Skip inputs that become empty after stripping (whitespace-only)
    assume(user_input.strip())
    
    # Act
    result = service.assemble_prompt(user_input)
    sanitized = result['user_input']
    
    # Assert - sanitized should be similar to original (allowing for whitespace normalization)
    # The core content should be preserved
    assert sanitized == user_input.strip(), \
        "Safe input should be preserved (with whitespace normalization)"


@given(user_input=st.text(min_size=0, max_size=1000))
def test_input_sanitization_removes_null_bytes(user_input):
    """
    Property 23: Input sanitization (null byte removal)
    
    For any user input, null bytes should be removed during sanitization.
    
    Validates: Requirements 10.4
    """
    # Arrange
    service = PromptService()
    input_with_nulls = user_input + '\x00' + 'test'
    
    # Act
    result = service.assemble_prompt(input_with_nulls)
    sanitized = result['user_input']
    
    # Assert - no null bytes in sanitized output
    assert '\x00' not in sanitized


def test_empty_input_handling():
    """
    Property 23: Input sanitization (empty input)
    
    Empty input should raise a ValueError.
    
    Validates: Requirements 10.3, 10.4
    """
    # Arrange
    service = PromptService()
    
    # Act & Assert - empty input should raise ValueError
    with pytest.raises(ValueError, match="User input cannot be empty"):
        service.assemble_prompt("")
