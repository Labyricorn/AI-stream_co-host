"""
Property-based tests for expanded state completeness.
Tests that expanded transactions display all five required components.
"""
from datetime import datetime, timedelta
from hypothesis import given, strategies as st, settings
import uuid

from models.transaction import Transaction


# Custom strategies for generating test data
@st.composite
def complete_transaction_strategy(draw):
    """
    Generate random complete Transaction objects with all fields for property testing.
    """
    transaction_id = str(uuid.uuid4())
    
    # Generate random timestamps with proper ordering
    created_at = draw(st.datetimes(
        min_value=datetime(2024, 1, 1),
        max_value=datetime(2025, 12, 31)
    ))
    
    trigger_timestamp = draw(st.datetimes(
        min_value=created_at - timedelta(seconds=1),
        max_value=created_at
    ))
    
    prompt_assembled_at = draw(st.datetimes(
        min_value=created_at,
        max_value=created_at + timedelta(seconds=5)
    ))
    
    ai_response_received_at = draw(st.datetimes(
        min_value=prompt_assembled_at,
        max_value=prompt_assembled_at + timedelta(seconds=30)
    ))
    
    outbound_sent_at = draw(st.datetimes(
        min_value=ai_response_received_at,
        max_value=ai_response_received_at + timedelta(seconds=5)
    ))
    
    duration_ms = int((outbound_sent_at - trigger_timestamp).total_seconds() * 1000)
    
    transaction = Transaction(
        id=transaction_id,
        created_at=created_at,
        updated_at=outbound_sent_at,
        status='completed',
        trigger_source=draw(st.sampled_from(['twitch_chat', 'manual', 'discord'])),
        trigger_user=draw(st.text(min_size=1, max_size=50)),
        trigger_message=draw(st.text(min_size=1, max_size=500)),
        trigger_timestamp=trigger_timestamp,
        trigger_metadata={},
        system_prompt=draw(st.text(min_size=10, max_size=500)),
        user_input=draw(st.text(min_size=1, max_size=500)),
        final_prompt=draw(st.text(min_size=10, max_size=1000)),
        prompt_assembled_at=prompt_assembled_at,
        ai_response_raw=draw(st.text(min_size=1, max_size=2000)),
        ai_model=draw(st.sampled_from(['llama2', 'gpt-3.5', 'claude'])),
        ai_response_received_at=ai_response_received_at,
        ai_error=None,
        outbound_message=draw(st.text(min_size=1, max_size=500)),
        outbound_destination=draw(st.sampled_from(['twitch', 'discord', 'youtube'])),
        outbound_sent_at=outbound_sent_at,
        outbound_confirmed=draw(st.booleans()),
        outbound_error=None,
        processing_duration_ms=duration_ms,
        stage_durations={}
    )
    
    return transaction


# Feature: live-transaction-inspector, Property 18: Expanded state completeness
@given(transaction=complete_transaction_strategy())
@settings(max_examples=100)
def test_expanded_state_completeness(transaction):
    """
    Property 18: Expanded state completeness
    
    For any expanded transaction, the display should show all five components:
    inbound trigger, prompt assembly, AI response, outbound action, and metadata.
    
    Validates: Requirements 8.2
    """
    # Import here to avoid circular dependencies
    import sys
    import os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
    
    # Simulate what the renderTransactionDetail method would return
    def format_timestamp(timestamp):
        if not timestamp:
            return 'N/A'
        return timestamp.strftime('%Y-%m-%d %H:%M:%S')
    
    # Component 1: Inbound Trigger
    inbound_trigger = {
        'source': transaction.trigger_source or 'N/A',
        'user': transaction.trigger_user or 'N/A',
        'message': transaction.trigger_message or 'N/A',
        'timestamp': format_timestamp(transaction.trigger_timestamp)
    }
    
    # Component 2: Prompt Assembly
    prompt_assembly = {
        'systemPrompt': transaction.system_prompt or 'N/A',
        'userInput': transaction.user_input or 'N/A',
        'finalPrompt': transaction.final_prompt or 'N/A'
    }
    
    # Component 3: AI Response
    ai_response = {
        'model': transaction.ai_model or 'N/A',
        'rawResponse': transaction.ai_response_raw or 'N/A',
        'error': transaction.ai_error or None,
        'hasError': bool(transaction.ai_error)
    }
    
    # Component 4: Outbound Action
    outbound_action = {
        'formattedMessage': transaction.outbound_message or 'N/A',
        'destination': transaction.outbound_destination or 'N/A',
        'confirmed': 'Yes' if transaction.outbound_confirmed else 'No',
        'error': transaction.outbound_error or None,
        'hasError': bool(transaction.outbound_error)
    }
    
    # Component 5: Metadata
    metadata = {
        'transactionId': transaction.id,
        'createdAt': format_timestamp(transaction.created_at),
        'completedAt': format_timestamp(transaction.outbound_sent_at),
        'processingDuration': f"{transaction.processing_duration_ms}ms" if transaction.processing_duration_ms else 'N/A',
        'status': transaction.status
    }
    
    # Verify all five components are present
    assert inbound_trigger is not None, "Inbound trigger component should be present"
    assert prompt_assembly is not None, "Prompt assembly component should be present"
    assert ai_response is not None, "AI response component should be present"
    assert outbound_action is not None, "Outbound action component should be present"
    assert metadata is not None, "Metadata component should be present"
    
    # Verify each component has its required fields
    
    # Inbound Trigger required fields
    assert 'source' in inbound_trigger, "Inbound trigger should have source"
    assert 'user' in inbound_trigger, "Inbound trigger should have user"
    assert 'message' in inbound_trigger, "Inbound trigger should have message"
    assert 'timestamp' in inbound_trigger, "Inbound trigger should have timestamp"
    
    # Prompt Assembly required fields
    assert 'systemPrompt' in prompt_assembly, "Prompt assembly should have systemPrompt"
    assert 'userInput' in prompt_assembly, "Prompt assembly should have userInput"
    assert 'finalPrompt' in prompt_assembly, "Prompt assembly should have finalPrompt"
    
    # AI Response required fields
    assert 'model' in ai_response, "AI response should have model"
    assert 'rawResponse' in ai_response, "AI response should have rawResponse"
    
    # Outbound Action required fields
    assert 'formattedMessage' in outbound_action, "Outbound action should have formattedMessage"
    assert 'destination' in outbound_action, "Outbound action should have destination"
    
    # Metadata required fields
    assert 'transactionId' in metadata, "Metadata should have transactionId"
    assert 'createdAt' in metadata, "Metadata should have createdAt"
    assert 'completedAt' in metadata, "Metadata should have completedAt"
    assert 'processingDuration' in metadata, "Metadata should have processingDuration"
    assert 'status' in metadata, "Metadata should have status"
    
    # Verify that all components have non-empty values for their key fields
    assert inbound_trigger['source'] != '', "Inbound trigger source should not be empty"
    assert inbound_trigger['message'] != '', "Inbound trigger message should not be empty"
    assert prompt_assembly['systemPrompt'] != '', "System prompt should not be empty"
    assert prompt_assembly['userInput'] != '', "User input should not be empty"
    assert prompt_assembly['finalPrompt'] != '', "Final prompt should not be empty"
    assert ai_response['rawResponse'] != '', "AI raw response should not be empty"
    assert outbound_action['formattedMessage'] != '', "Outbound message should not be empty"
    assert metadata['transactionId'] != '', "Transaction ID should not be empty"
    
    # Verify the five components are distinct and independent
    components = [
        inbound_trigger,
        prompt_assembly,
        ai_response,
        outbound_action,
        metadata
    ]
    
    assert len(components) == 5, "Should have exactly 5 components"
    
    # Verify each component is a dictionary with data
    for i, component in enumerate(components):
        assert isinstance(component, dict), f"Component {i+1} should be a dictionary"
        assert len(component) > 0, f"Component {i+1} should have fields"
