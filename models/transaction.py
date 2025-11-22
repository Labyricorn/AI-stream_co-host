"""
Transaction data model for Live Transaction Inspector.
Represents a complete AI interaction from trigger to response.
"""
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Optional, Dict, Any
import json


@dataclass
class Transaction:
    """
    Represents a complete AI interaction cycle from trigger to final output.
    """
    # Core fields
    id: str
    created_at: datetime
    updated_at: datetime
    status: str  # 'pending', 'processing', 'completed', 'failed'
    
    # Inbound Trigger
    trigger_source: str  # 'twitch_chat', 'manual', etc.
    trigger_user: Optional[str]
    trigger_message: str
    trigger_timestamp: datetime
    trigger_metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Prompt Assembly
    system_prompt: Optional[str] = None
    user_input: Optional[str] = None
    final_prompt: Optional[str] = None
    prompt_assembled_at: Optional[datetime] = None
    
    # AI Response
    ai_response_raw: Optional[str] = None
    ai_model: Optional[str] = None
    ai_response_received_at: Optional[datetime] = None
    ai_error: Optional[str] = None
    
    # Outbound Action
    outbound_message: Optional[str] = None
    outbound_destination: Optional[str] = None
    outbound_sent_at: Optional[datetime] = None
    outbound_confirmed: bool = False
    outbound_error: Optional[str] = None
    
    # Metadata
    processing_duration_ms: Optional[int] = None
    stage_durations: Dict[str, int] = field(default_factory=dict)
    
    # Phase 2: Context Integration
    context_snapshot_id: Optional[str] = None  # Reference to context snapshot
    context_included: bool = False  # Whether context was used in prompt
    
    def to_dict(self) -> Dict[str, Any]:
        """
        Convert transaction to dictionary for JSON serialization.
        Handles datetime conversion to ISO format strings.
        """
        data = asdict(self)
        
        # Convert datetime objects to ISO format strings
        datetime_fields = [
            'created_at', 'updated_at', 'trigger_timestamp',
            'prompt_assembled_at', 'ai_response_received_at', 'outbound_sent_at'
        ]
        
        for field_name in datetime_fields:
            if data.get(field_name) and isinstance(data[field_name], datetime):
                data[field_name] = data[field_name].isoformat()
        
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Transaction':
        """
        Create Transaction from dictionary.
        Handles datetime parsing from ISO format strings.
        """
        # Parse datetime fields
        datetime_fields = [
            'created_at', 'updated_at', 'trigger_timestamp',
            'prompt_assembled_at', 'ai_response_received_at', 'outbound_sent_at'
        ]
        
        parsed_data = data.copy()
        
        for field_name in datetime_fields:
            if parsed_data.get(field_name):
                if isinstance(parsed_data[field_name], str):
                    parsed_data[field_name] = datetime.fromisoformat(parsed_data[field_name])
        
        # Parse JSON fields if they're strings
        if isinstance(parsed_data.get('trigger_metadata'), str):
            parsed_data['trigger_metadata'] = json.loads(parsed_data['trigger_metadata'])
        
        if isinstance(parsed_data.get('stage_durations'), str):
            parsed_data['stage_durations'] = json.loads(parsed_data['stage_durations'])
        
        return cls(**parsed_data)
