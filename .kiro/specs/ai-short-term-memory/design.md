# Design Document

## Overview

The AI's Short-Term Memory Widget is a real-time visualization component that makes the AI's context awareness tangible and transparent. Building on the Live Transaction Inspector from Phase 1, this feature adds a dedicated widget to the admin dashboard that displays exactly what information the AI has access to when generating responses. The widget consists of two synchronized panes: the Live Chat Pane showing recent chat messages, and the Live Transcript Pane showing rolling speech-to-text data.

This design transforms the abstract concept of "AI context" into a concrete, visual representation. Administrators can see at a glance what the AI "knows," verify that context is being captured correctly, and diagnose issues when the AI produces unexpected responses. The widget integrates seamlessly with the existing prompt assembly system, ensuring that what is displayed matches exactly what is sent to Ollama.

The architecture extends Phase 1's transaction pipeline by adding context capture and storage, while maintaining the same patterns for real-time updates, data persistence, and user interaction.

## Architecture

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Admin Dashboard                           │
│  ┌──────────────────────────────────────────────────────┐  │
│  │         Live Transaction Inspector (Phase 1)         │  │
│  └──────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────┐  │
│  │      AI's Short-Term Memory Widget (Phase 2)         │  │
│  │  ┌──────────────────┐  ┌──────────────────────────┐ │  │
│  │  │ Live Chat Pane   │  │ Live Transcript Pane     │ │  │
│  │  │ (15 messages)    │  │ (Rolling STT text)       │ │  │
│  │  └──────────────────┘  └──────────────────────────┘ │  │
│  │  [Context Flash Indicator] [Export] [Settings]      │  │
│  └──────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
         ▲                                    ▲
         │ WebSocket                          │ WebSocket
         │ (context updates)                  │ (context snapshots)
         │                                    │
┌────────┴────────────────────────────────────┴────────────────┐
│                    Flask Backend                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │           Context Management Service                  │   │
│  │  - Chat message buffer (configurable 5-50)           │   │
│  │  - Transcript buffer (configurable 500-5000 chars)   │   │
│  │  - Context snapshot creation                         │   │
│  │  - Context-to-transaction linking                    │   │
│  └──────────────────────────────────────────────────────┘   │
│  ┌──────────────────────────────────────────────────────┐   │
│  │      Enhanced Prompt Assembly Service                 │   │
│  │  - Retrieves context from Context Service            │   │
│  │  - Assembles prompts with context                    │   │
│  │  - Creates context snapshot reference                │   │
│  └──────────────────────────────────────────────────────┘   │
│  ┌──────────────────────────────────────────────────────┐   │
│  │           Context Repository (SQLite)                 │   │
│  │  - context_messages table                            │   │
│  │  - context_transcripts table                         │   │
│  │  - context_snapshots table                           │   │
│  │  - context_config table                              │   │
│  └──────────────────────────────────────────────────────┘   │
└───────────────────────────────────────────────────────────────┘
         ▲                                    ▲
         │ HTTP POST                          │ HTTP POST / WebSocket
         │ (chat messages)                    │ (STT data)
         │                                    │
┌────────┴────────────┐          ┌───────────┴──────────────┐
│   Streamer.bot      │          │   STT Service            │
│   (Twitch Chat)     │          │   (Speech-to-Text)       │
└─────────────────────┘          └──────────────────────────┘
```

### Component Architecture

The system extends Phase 1's layered architecture with new context-aware components:

1. **Web Layer**: New API endpoints for context management and configuration
2. **Service Layer**: Context management service and enhanced prompt assembly
3. **Data Layer**: New tables for context storage and snapshots
4. **Real-time Layer**: WebSocket events for context updates and flashes
5. **Integration Layer**: New STT service client for transcript ingestion

### Data Flow

**Chat Message Flow:**
1. Streamer.bot sends chat message via webhook
2. Webhook handler forwards to Context Management Service
3. Context Service adds message to chat buffer (FIFO)
4. Context Service persists message to database
5. WebSocket server broadcasts context update to dashboard
6. Live Chat Pane updates in real-time

**Transcript Flow:**
1. STT Service sends transcript segment via webhook or WebSocket
2. Context Service appends to transcript buffer
3. Context Service trims buffer if exceeds max size
4. Context Service persists transcript segment
5. WebSocket server broadcasts transcript update
6. Live Transcript Pane updates in real-time

**Context Usage Flow:**
1. AI transaction begins (Phase 1 pipeline)
2. Prompt Assembly Service requests current context
3. Context Service returns chat messages and transcript
4. Context Service creates snapshot with unique ID
5. Prompt Assembly includes context and snapshot ID
6. Transaction record links to snapshot ID
7. WebSocket broadcasts context flash event
8. Memory Widget highlights for 2 seconds

## Components and Interfaces


### 1. Context Management Service (`services/context_service.py`)

Core service for managing the AI's working memory.

**Responsibilities:**
- Maintain chat message buffer with configurable size
- Maintain transcript buffer with configurable character limit
- Create and store context snapshots
- Provide context data to prompt assembly
- Handle context clearing and refresh operations
- Emit real-time context update events

**Interface:**
```python
class ContextService:
    def add_chat_message(self, message: ChatMessage) -> None:
        """Add message to chat buffer, removing oldest if at limit."""
        pass
    
    def add_transcript_segment(self, segment: TranscriptSegment) -> None:
        """Append transcript text, trimming if exceeds max size."""
        pass
    
    def get_current_context(self) -> ContextData:
        """Retrieve current chat messages and transcript for prompt assembly."""
        pass
    
    def create_snapshot(self, transaction_id: str) -> str:
        """Create immutable snapshot of current context, return snapshot ID."""
        pass
    
    def get_snapshot(self, snapshot_id: str) -> ContextSnapshot:
        """Retrieve frozen context snapshot by ID."""
        pass
    
    def clear_chat_context(self) -> None:
        """Remove all messages from chat buffer."""
        pass
    
    def clear_transcript_context(self) -> None:
        """Remove all text from transcript buffer."""
        pass
    
    def update_config(self, config: ContextConfig) -> None:
        """Update context window parameters."""
        pass
    
    def get_config(self) -> ContextConfig:
        """Get current context configuration."""
        pass
```

### 2. Enhanced Prompt Assembly Service (`services/prompt_service.py`)

Extended from Phase 1 to incorporate context data.

**New Responsibilities:**
- Request context from Context Service
- Include context in prompt construction
- Link prompts to context snapshots
- Format context for Ollama consumption

**Enhanced Interface:**
```python
class PromptService:
    def assemble_prompt(self, user_input: str, include_context: bool = True) -> dict:
        """
        Assemble complete prompt with optional context.
        Returns dict with system_prompt, user_input, context, final_prompt, and snapshot_id.
        """
        pass
    
    def format_context_for_prompt(self, context: ContextData) -> str:
        """Format context data into prompt-ready text."""
        pass
```

### 3. STT Service Client (`clients/stt_client.py`)

New client for receiving speech-to-text data.

**Responsibilities:**
- Receive transcript segments from STT service
- Handle connection management
- Forward transcript data to Context Service
- Provide STT service health status

**Interface:**
```python
class STTClient:
    def start_listening(self) -> None:
        """Begin receiving transcript data from STT service."""
        pass
    
    def stop_listening(self) -> None:
        """Stop receiving transcript data."""
        pass
    
    def health_check(self) -> bool:
        """Check if STT service is available."""
        pass
    
    def get_status(self) -> dict:
        """Get current connection status and metadata."""
        pass
```

### 4. Context Repository (`repositories/context_repository.py`)

Data access layer for context storage.

**Responsibilities:**
- CRUD operations for chat messages
- CRUD operations for transcript segments
- Snapshot creation and retrieval
- Context configuration persistence
- Query optimization for context retrieval

**Interface:**
```python
class ContextRepository:
    def save_chat_message(self, message: ChatMessage) -> None:
        """Persist chat message to database."""
        pass
    
    def get_recent_chat_messages(self, limit: int) -> List[ChatMessage]:
        """Retrieve most recent chat messages."""
        pass
    
    def save_transcript_segment(self, segment: TranscriptSegment) -> None:
        """Persist transcript segment to database."""
        pass
    
    def get_recent_transcript(self, char_limit: int) -> str:
        """Retrieve recent transcript text up to character limit."""
        pass
    
    def create_snapshot(self, snapshot: ContextSnapshot) -> str:
        """Save context snapshot, return snapshot ID."""
        pass
    
    def get_snapshot(self, snapshot_id: str) -> ContextSnapshot:
        """Retrieve snapshot by ID."""
        pass
    
    def clear_chat_messages(self) -> None:
        """Delete all chat messages from buffer."""
        pass
    
    def clear_transcript_segments(self) -> None:
        """Delete all transcript segments from buffer."""
        pass
    
    def save_config(self, config: ContextConfig) -> None:
        """Persist context configuration."""
        pass
    
    def get_config(self) -> ContextConfig:
        """Retrieve context configuration."""
        pass
```

### 5. Context API Routes (`routes/context_api.py`)

New Flask blueprint for context management endpoints.

**Endpoints:**
- `GET /api/context/current`: Get current context data
- `GET /api/context/snapshot/<snapshot_id>`: Get specific snapshot
- `POST /api/context/chat`: Add chat message (for testing)
- `POST /api/context/transcript`: Add transcript segment
- `DELETE /api/context/chat`: Clear chat context
- `DELETE /api/context/transcript`: Clear transcript context
- `POST /api/context/refresh`: Refresh context from backend
- `GET /api/context/config`: Get context configuration
- `PUT /api/context/config`: Update context configuration
- `POST /api/context/export`: Export current context as JSON

**Request/Response Examples:**

```python
# GET /api/context/current
{
  "chat_messages": [
    {
      "id": "msg-uuid",
      "username": "viewer123",
      "message": "What is Python?",
      "timestamp": "2025-11-20T10:30:00Z",
      "platform": "twitch"
    }
  ],
  "transcript": {
    "text": "So today we're going to build a web scraper...",
    "segments": [
      {
        "text": "So today we're going to build a web scraper",
        "timestamp": "2025-11-20T10:29:45Z"
      }
    ],
    "total_chars": 1234
  },
  "config": {
    "chat_message_limit": 15,
    "transcript_char_limit": 2000
  }
}
```

### 6. Memory Widget UI (`static/js/memory-widget.js`)

New JavaScript module for the Memory Widget component.

**Responsibilities:**
- Render Live Chat Pane with scrolling messages
- Render Live Transcript Pane with rolling text
- Handle context flash animations
- Manage search/filter within context
- Handle export functionality
- Display configuration controls

**Interface:**
```javascript
class MemoryWidget {
    constructor(containerId) { }
    
    initialize() {
        // Set up widget UI and event listeners
    }
    
    updateChatMessages(messages) {
        // Update Live Chat Pane with new messages
    }
    
    updateTranscript(transcript) {
        // Update Live Transcript Pane with new text
    }
    
    flashContext() {
        // Trigger 2-second highlight animation
    }
    
    showSnapshot(snapshotId) {
        // Display frozen context snapshot in modal
    }
    
    exportContext() {
        // Trigger context export download
    }
    
    updateConfig(config) {
        // Apply new configuration settings
    }
    
    highlightSearch(query) {
        // Highlight matching text in both panes
    }
    
    clearHighlights() {
        // Remove search highlighting
    }
}
```

## Data Models


### ChatMessage Model

Represents a single chat message in the context window.

```python
@dataclass
class ChatMessage:
    id: str  # UUID
    username: str
    message: str
    timestamp: datetime
    platform: str  # 'twitch', 'youtube', etc.
    metadata: dict  # Additional platform-specific data
    created_at: datetime  # When added to system
```

### TranscriptSegment Model

Represents a segment of speech-to-text transcript.

```python
@dataclass
class TranscriptSegment:
    id: str  # UUID
    text: str
    timestamp: datetime
    confidence: float  # STT confidence score (0.0-1.0)
    speaker: str  # Optional speaker identification
    created_at: datetime  # When added to system
```

### ContextData Model

Represents the current working memory of the AI.

```python
@dataclass
class ContextData:
    chat_messages: List[ChatMessage]
    transcript_text: str  # Concatenated transcript
    transcript_segments: List[TranscriptSegment]
    total_chat_messages: int
    total_transcript_chars: int
    retrieved_at: datetime
```

### ContextSnapshot Model

Immutable snapshot of context at a specific moment.

```python
@dataclass
class ContextSnapshot:
    id: str  # UUID
    transaction_id: str  # Link to transaction that used this context
    chat_messages: List[ChatMessage]  # Frozen copy
    transcript_text: str  # Frozen copy
    transcript_segments: List[TranscriptSegment]  # Frozen copy
    created_at: datetime
    config_at_snapshot: ContextConfig  # Configuration when snapshot was taken
```

### ContextConfig Model

Configuration parameters for context window.

```python
@dataclass
class ContextConfig:
    chat_message_limit: int  # 5-50
    transcript_char_limit: int  # 500-5000
    updated_at: datetime
    updated_by: str  # 'system' or 'admin'
```

### Database Schema

**context_messages table:**
```sql
CREATE TABLE context_messages (
    id TEXT PRIMARY KEY,
    username TEXT NOT NULL,
    message TEXT NOT NULL,
    timestamp TIMESTAMP NOT NULL,
    platform TEXT NOT NULL,
    metadata TEXT,  -- JSON
    created_at TIMESTAMP NOT NULL
);

CREATE INDEX idx_context_messages_created_at ON context_messages(created_at DESC);
CREATE INDEX idx_context_messages_timestamp ON context_messages(timestamp DESC);
```

**context_transcripts table:**
```sql
CREATE TABLE context_transcripts (
    id TEXT PRIMARY KEY,
    text TEXT NOT NULL,
    timestamp TIMESTAMP NOT NULL,
    confidence REAL,
    speaker TEXT,
    created_at TIMESTAMP NOT NULL
);

CREATE INDEX idx_context_transcripts_created_at ON context_transcripts(created_at DESC);
CREATE INDEX idx_context_transcripts_timestamp ON context_transcripts(timestamp DESC);
```

**context_snapshots table:**
```sql
CREATE TABLE context_snapshots (
    id TEXT PRIMARY KEY,
    transaction_id TEXT NOT NULL,
    chat_messages_json TEXT NOT NULL,  -- JSON array
    transcript_text TEXT NOT NULL,
    transcript_segments_json TEXT NOT NULL,  -- JSON array
    config_json TEXT NOT NULL,  -- JSON object
    created_at TIMESTAMP NOT NULL,
    FOREIGN KEY (transaction_id) REFERENCES transactions(id)
);

CREATE INDEX idx_context_snapshots_transaction ON context_snapshots(transaction_id);
CREATE INDEX idx_context_snapshots_created_at ON context_snapshots(created_at DESC);
```

**context_config table:**
```sql
CREATE TABLE context_config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    updated_by TEXT NOT NULL
);
```

### Enhanced Transaction Model

The existing Transaction model from Phase 1 is extended with context reference:

```python
@dataclass
class Transaction:
    # ... existing fields from Phase 1 ...
    
    # New Phase 2 fields
    context_snapshot_id: str  # Reference to context snapshot
    context_included: bool  # Whether context was used in prompt
```

**Migration for transactions table:**
```sql
ALTER TABLE transactions ADD COLUMN context_snapshot_id TEXT;
ALTER TABLE transactions ADD COLUMN context_included INTEGER DEFAULT 0;
CREATE INDEX idx_transactions_context_snapshot ON transactions(context_snapshot_id);
```

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*


### Property Reflection

Before defining the final correctness properties, I've analyzed the acceptance criteria for logical redundancy:

**Redundancies Identified:**
1. Properties 1.1 and 1.4 both test buffer size limits - can be combined into one property about buffer size constraints
2. Properties 3.3, 3.5, and 8.4 all test snapshot creation and immutability - can be combined into a comprehensive snapshot property
3. Properties 7.2, 7.3, and 7.4 all test export completeness - can be combined into one comprehensive export property
4. Properties 8.1 and 8.2 both test consistency between display and usage - can be combined
5. Properties 6.1 and 6.2 both test search highlighting - can be combined into one property

**Final Property Set:**
After eliminating redundancy, we have 28 unique correctness properties that provide comprehensive coverage without overlap.

### Property 1: Chat buffer FIFO behavior
*For any* chat message buffer at or near capacity and any new message, adding the message should result in the buffer containing the new message and, if at capacity, the oldest message should be removed.
**Validates: Requirements 1.2**

### Property 2: Message display completeness
*For any* chat message displayed in the Live Chat Pane, the rendered output should include the username, timestamp, and message content.
**Validates: Requirements 1.3**

### Property 3: Buffer size constraint enforcement
*For any* context configuration with a chat message limit, the displayed buffer should never exceed that limit and should contain exactly that many messages when sufficient messages exist.
**Validates: Requirements 1.1, 1.4**

### Property 4: Message preservation in snapshots
*For any* chat message included in a context snapshot, retrieving the snapshot should return the exact same message text with no modifications.
**Validates: Requirements 1.5**

### Property 5: Transcript append behavior
*For any* current transcript buffer and new transcript segment, appending the segment should result in the transcript containing both the original text and the new segment text.
**Validates: Requirements 2.2**

### Property 6: Transcript buffer trimming
*For any* transcript buffer that exceeds the character limit, trimming should result in text under the limit that maintains complete segment boundaries.
**Validates: Requirements 2.3**

### Property 7: Transcript segment timestamp presence
*For any* transcript segment displayed in the Live Transcript Pane, the rendered output should include the segment's timestamp.
**Validates: Requirements 2.4**

### Property 8: Context flash event emission
*For any* AI response that uses context data, a context flash event should be emitted to the WebSocket clients.
**Validates: Requirements 3.1**

### Property 9: Context snapshot immutability
*For any* context snapshot created during prompt assembly, retrieving the snapshot at any later time should return identical data to what existed at snapshot creation time, and the snapshot should be linked to the transaction.
**Validates: Requirements 3.3, 3.5, 8.4**

### Property 10: Transaction-snapshot linking
*For any* transaction that uses context, the transaction record should contain a non-null context_snapshot_id that references a valid snapshot.
**Validates: Requirements 3.4**

### Property 11: Configuration immediate application
*For any* context configuration change, the displayed buffer should immediately reflect the new limits by adjusting the number of messages or transcript length shown.
**Validates: Requirements 4.3**

### Property 12: Configuration persistence round-trip
*For any* context configuration update, persisting the configuration and then retrieving it should return the same values.
**Validates: Requirements 4.4**

### Property 13: Configuration affects prompt assembly
*For any* context configuration change, subsequent prompt assemblies should retrieve context using the new limits.
**Validates: Requirements 4.5**

### Property 14: Chat context clearing
*For any* chat message buffer state, executing a clear operation should result in zero messages in the buffer.
**Validates: Requirements 5.1**

### Property 15: Transcript context clearing
*For any* transcript buffer state, executing a clear operation should result in empty transcript text.
**Validates: Requirements 5.2**

### Property 16: Context refresh synchronization
*For any* backend context state, executing a refresh operation should result in the UI displaying data that matches the backend state.
**Validates: Requirements 5.3**

### Property 17: Clear operation logging
*For any* context clear operation (chat or transcript), a log entry should be created with a timestamp recording the action.
**Validates: Requirements 5.4**

### Property 18: Post-clear functionality
*For any* cleared context buffer, adding new entries should work normally and the buffer should accept and display the new data.
**Validates: Requirements 5.5**

### Property 19: Search highlighting correctness
*For any* search query applied to chat messages or transcript text, all and only the entries containing the query text should be highlighted.
**Validates: Requirements 6.1, 6.2**

### Property 20: Search match count accuracy
*For any* search query, the displayed match count should equal the actual number of messages or text occurrences containing the query.
**Validates: Requirements 6.3**

### Property 21: Search clear removes highlights
*For any* search state with highlighted results, clearing the search should result in no highlighted entries.
**Validates: Requirements 6.4**

### Property 22: Context export completeness
*For any* current context state, exporting should produce valid JSON containing all chat messages with metadata, all transcript segments with timestamps, and the current configuration.
**Validates: Requirements 7.1, 7.2, 7.3, 7.4**

### Property 23: Export filename timestamp
*For any* context export operation, the generated filename should contain a timestamp in ISO format.
**Validates: Requirements 7.5**

### Property 24: Display-usage consistency
*For any* prompt assembly operation, the context data used should be identical to what is currently displayed in the Memory Widget, applying the same filtering and truncation rules.
**Validates: Requirements 8.1, 8.2**

### Property 25: Context update notification
*For any* context update (new message or transcript segment), an event should be emitted that can be received by the prompt assembly system.
**Validates: Requirements 8.3**

### Property 26: Bidirectional context navigation
*For any* transaction with a context snapshot, following the snapshot reference should return the context data, and the snapshot should reference back to the transaction.
**Validates: Requirements 8.5**

### Property 27: Initial widget load displays current state
*For any* current context state (messages and transcript), loading the Memory Widget should display that exact state.
**Validates: Requirements 2.1**

### Property 28: Chronological message ordering
*For any* set of chat messages displayed in the Live Chat Pane, they should be ordered by their timestamp in chronological order (oldest to newest in buffer, newest at bottom).
**Validates: Requirements 1.1**

## Error Handling


### Error Categories

1. **STT Service Errors**: Connection failures, malformed transcript data, service unavailability
2. **Context Buffer Errors**: Buffer overflow, invalid message format, snapshot creation failures
3. **Configuration Errors**: Invalid configuration values, persistence failures
4. **Export Errors**: JSON serialization failures, file generation errors
5. **Synchronization Errors**: WebSocket disconnections, state mismatch between frontend and backend

### Error Handling Strategy

**STT Service Connection Errors:**
- Display clear status message in Live Transcript Pane when disconnected
- Attempt automatic reconnection with exponential backoff
- Log all connection failures with timestamps
- Continue operating with chat context only (graceful degradation)
- Provide manual reconnect button in widget settings

**Context Buffer Overflow:**
- Implement FIFO eviction for chat messages (automatic)
- Implement character-based trimming for transcripts (automatic)
- Log when buffers reach capacity
- Never reject new data due to buffer limits
- Ensure atomic operations to prevent partial updates

**Invalid Message Format:**
- Validate all incoming messages against schema
- Log validation failures with details
- Reject invalid messages without adding to buffer
- Return 400 Bad Request with specific error message
- Continue processing valid messages

**Snapshot Creation Failures:**
- Log failure with full context state
- Mark transaction with error flag
- Continue transaction processing without snapshot
- Display warning in admin dashboard
- Retry snapshot creation once

**Configuration Validation Errors:**
- Validate configuration values against allowed ranges
- Reject invalid configurations with specific error messages
- Preserve previous valid configuration on failure
- Log all configuration change attempts
- Display validation errors in settings UI

**Export Failures:**
- Catch JSON serialization errors
- Log export failures with context state summary
- Display user-friendly error message
- Provide option to retry export
- Fall back to partial export if possible

**WebSocket Disconnection:**
- Client-side automatic reconnection (inherited from Phase 1)
- Display connection status indicator in widget
- Queue context updates during disconnection
- Sync state on reconnection
- Provide manual refresh button

### Error Response Format

```json
{
  "success": false,
  "error": {
    "code": "CONTEXT_BUFFER_OVERFLOW",
    "message": "Chat message buffer exceeded maximum size",
    "details": {
      "current_size": 50,
      "max_size": 50,
      "action_taken": "oldest_message_removed"
    }
  }
}
```

## Testing Strategy

### Unit Testing

The system will use pytest for unit testing with the following focus areas:

**Context Service Tests:**
- Chat message buffer FIFO behavior
- Transcript buffer append and trim logic
- Snapshot creation and retrieval
- Configuration updates and validation
- Clear operations

**Context Repository Tests:**
- CRUD operations for messages and transcripts
- Snapshot persistence and retrieval
- Configuration persistence
- Query performance with large datasets
- Transaction-snapshot linking

**STT Client Tests:**
- Connection management
- Transcript segment parsing
- Health check functionality
- Reconnection logic
- Error handling

**Prompt Service Integration Tests:**
- Context retrieval and inclusion in prompts
- Snapshot creation during assembly
- Configuration-aware context limits
- Context formatting for Ollama

**Memory Widget Tests:**
- Message rendering with all required fields
- Transcript display and updates
- Search and highlighting logic
- Export functionality
- Configuration UI updates

### Property-Based Testing

The system will use Hypothesis for property-based testing to verify universal properties across many inputs. Each property-based test will run a minimum of 100 iterations.

**Property Test Focus Areas:**

**Buffer Management Properties:**
- Chat buffer FIFO behavior (Property 1)
- Buffer size constraint enforcement (Property 3)
- Transcript append behavior (Property 5)
- Transcript buffer trimming (Property 6)

**Data Integrity Properties:**
- Message preservation in snapshots (Property 4)
- Context snapshot immutability (Property 9)
- Configuration persistence round-trip (Property 12)

**Display and Rendering Properties:**
- Message display completeness (Property 2)
- Transcript segment timestamp presence (Property 7)
- Chronological message ordering (Property 28)

**Search and Filter Properties:**
- Search highlighting correctness (Property 19)
- Search match count accuracy (Property 20)
- Search clear removes highlights (Property 21)

**Configuration Properties:**
- Configuration immediate application (Property 11)
- Configuration affects prompt assembly (Property 13)

**Clear and Refresh Properties:**
- Chat context clearing (Property 14)
- Transcript context clearing (Property 15)
- Context refresh synchronization (Property 16)
- Post-clear functionality (Property 18)

**Export Properties:**
- Context export completeness (Property 22)
- Export filename timestamp (Property 23)

**Integration Properties:**
- Display-usage consistency (Property 24)
- Transaction-snapshot linking (Property 10)
- Bidirectional context navigation (Property 26)

Each property-based test will be tagged with a comment explicitly referencing the correctness property from this design document using the format: `# Feature: ai-short-term-memory, Property X: [property text]`

### Integration Testing

**End-to-End Context Flow:**
- Chat message ingestion through display
- Transcript ingestion through display
- Context usage in prompt assembly
- Snapshot creation and retrieval
- Export functionality

**WebSocket Real-Time Updates:**
- Context updates broadcast to connected clients
- Context flash events on AI response
- Configuration changes propagated to clients
- Reconnection and state synchronization

**Cross-Component Integration:**
- Context Service ↔ Prompt Service integration
- Context Service ↔ Transaction Service integration
- Memory Widget ↔ Transaction Inspector integration
- STT Client ↔ Context Service integration

**User Interaction Flows:**
- Administrator clears context and adds new data
- Administrator changes configuration and verifies immediate effect
- Administrator searches context and exports results
- Administrator views transaction and navigates to snapshot

### Performance Testing

**Load Testing:**
- High-frequency message ingestion (100+ messages/second)
- Large transcript buffer management (5000+ characters)
- Concurrent snapshot creation
- Multiple WebSocket clients receiving updates

**Latency Testing:**
- Context update propagation to UI (< 100ms requirement)
- Search highlighting response time (< 200ms requirement)
- Configuration change application (< 100ms requirement)
- Export generation time (< 2s for typical context)

**Memory Testing:**
- Buffer memory usage with maximum configuration
- Snapshot storage growth over time
- Memory leaks in long-running sessions
- Garbage collection of old snapshots

### Testing Tools

- **pytest**: Unit and integration testing framework
- **Hypothesis**: Property-based testing library
- **pytest-asyncio**: Async test support for WebSocket testing
- **pytest-mock**: Mocking utilities for external services
- **pytest-cov**: Code coverage reporting
- **selenium** (optional): End-to-end UI testing for Memory Widget

## Implementation Notes

### Technology Stack Summary

- **Backend**: Python 3.10+, Flask 2.3+, Flask-SocketIO 5.3+ (inherited from Phase 1)
- **Frontend**: Vanilla JavaScript (ES6+), HTML5, CSS3 (inherited from Phase 1)
- **Database**: SQLite 3.35+ with new context tables
- **Real-time**: WebSockets via Flask-SocketIO (inherited from Phase 1)
- **Testing**: pytest, Hypothesis (inherited from Phase 1)

### Project Structure Extensions

```
live-transaction-inspector/  (Phase 1 base)
├── services/
│   ├── context_service.py          # NEW: Context management
│   └── prompt_service.py           # MODIFIED: Enhanced with context
├── clients/
│   └── stt_client.py               # NEW: STT service integration
├── repositories/
│   └── context_repository.py       # NEW: Context data access
├── routes/
│   └── context_api.py              # NEW: Context API endpoints
├── static/
│   └── js/
│       ├── memory-widget.js        # NEW: Memory Widget component
│       └── app.js                  # MODIFIED: Integrate Memory Widget
└── tests/
    ├── test_context_service.py     # NEW
    ├── test_context_repository.py  # NEW
    ├── test_stt_client.py          # NEW
    └── property_tests/
        ├── test_buffer_management.py   # NEW
        ├── test_context_integrity.py   # NEW
        ├── test_context_search.py      # NEW
        └── test_context_export.py      # NEW
```

### Configuration Management Extensions

```python
# config.py (additions to Phase 1 config)
class Config:
    # ... existing Phase 1 configuration ...
    
    # Context Management
    DEFAULT_CHAT_MESSAGE_LIMIT = int(os.getenv('DEFAULT_CHAT_MESSAGE_LIMIT', 15))
    MIN_CHAT_MESSAGE_LIMIT = 5
    MAX_CHAT_MESSAGE_LIMIT = 50
    
    DEFAULT_TRANSCRIPT_CHAR_LIMIT = int(os.getenv('DEFAULT_TRANSCRIPT_CHAR_LIMIT', 2000))
    MIN_TRANSCRIPT_CHAR_LIMIT = 500
    MAX_TRANSCRIPT_CHAR_LIMIT = 5000
    
    # STT Service
    STT_SERVICE_URL = os.getenv('STT_SERVICE_URL', None)  # Optional
    STT_RECONNECT_DELAY_MS = int(os.getenv('STT_RECONNECT_DELAY_MS', 5000))
    STT_MAX_RECONNECT_ATTEMPTS = int(os.getenv('STT_MAX_RECONNECT_ATTEMPTS', 10))
    
    # Context Features
    CONTEXT_FLASH_DURATION_MS = int(os.getenv('CONTEXT_FLASH_DURATION_MS', 2000))
    CONTEXT_SNAPSHOT_RETENTION_DAYS = int(os.getenv('CONTEXT_SNAPSHOT_RETENTION_DAYS', 30))
```

### Database Migration

The application will automatically migrate the Phase 1 database to include Phase 2 tables:

```python
# repositories/context_repository.py
def migrate_database(db_path: str):
    """Add Phase 2 context tables to existing Phase 1 database."""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Check if migration needed
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='context_messages'")
    if cursor.fetchone():
        return  # Already migrated
    
    # Create context tables
    cursor.execute('''CREATE TABLE context_messages (...)''')
    cursor.execute('''CREATE TABLE context_transcripts (...)''')
    cursor.execute('''CREATE TABLE context_snapshots (...)''')
    cursor.execute('''CREATE TABLE context_config (...)''')
    
    # Alter transactions table
    cursor.execute('ALTER TABLE transactions ADD COLUMN context_snapshot_id TEXT')
    cursor.execute('ALTER TABLE transactions ADD COLUMN context_included INTEGER DEFAULT 0')
    
    # Create indexes
    cursor.execute('CREATE INDEX idx_context_messages_created_at ON context_messages(created_at DESC)')
    # ... additional indexes ...
    
    # Insert default configuration
    cursor.execute('''
        INSERT INTO context_config (key, value, updated_at, updated_by)
        VALUES ('chat_message_limit', '15', datetime('now'), 'system')
    ''')
    cursor.execute('''
        INSERT INTO context_config (key, value, updated_at, updated_by)
        VALUES ('transcript_char_limit', '2000', datetime('now'), 'system')
    ''')
    
    conn.commit()
    conn.close()
```

### WebSocket Event Protocol Extensions

**New Client → Server Events:**
- `subscribe_context`: Subscribe to context updates
- `unsubscribe_context`: Unsubscribe from context updates
- `request_context_snapshot`: Request specific snapshot by ID

**New Server → Client Events:**
- `context_updated`: Context buffer changed (chat or transcript)
- `context_flash`: Context was used in AI response
- `context_cleared`: Context buffer was cleared
- `context_config_updated`: Configuration changed
- `context_snapshot_created`: New snapshot available

**Event Payload Examples:**
```json
{
  "event": "context_updated",
  "data": {
    "type": "chat_message",
    "message": {
      "id": "msg-uuid",
      "username": "viewer123",
      "message": "What is Python?",
      "timestamp": "2025-11-20T10:30:00Z"
    },
    "buffer_size": 15
  }
}

{
  "event": "context_flash",
  "data": {
    "transaction_id": "txn-uuid",
    "snapshot_id": "snap-uuid",
    "timestamp": "2025-11-20T10:30:05Z"
  }
}
```

### Memory Widget UI Design

**Layout:**
```
┌─────────────────────────────────────────────────────────────┐
│ AI's Short-Term Memory                    [⚙️] [💾] [🔄]    │
├─────────────────────────────┬───────────────────────────────┤
│ Live Chat (15 messages)     │ Live Transcript (2000 chars)  │
│                             │                               │
│ [🔍 Search chat...]         │ [🔍 Search transcript...]     │
│                             │                               │
│ viewer1: Hello!             │ "So today we're going to      │
│ 10:29:45                    │ build a web scraper using     │
│                             │ Python. First, let's talk     │
│ viewer2: What is Python?    │ about the requests library    │
│ 10:29:50                    │ and how it works..."          │
│                             │                               │
│ [15 messages shown]         │ [1,234 / 2,000 chars]         │
│                             │                               │
│ [Clear Chat]                │ [Clear Transcript]            │
└─────────────────────────────┴───────────────────────────────┘
```

**Visual States:**
- **Normal**: Default appearance with subtle borders
- **Flashing**: Bright highlight animation for 2 seconds when context used
- **Searching**: Highlighted matches with yellow background
- **Disconnected** (transcript): Gray overlay with "STT Service Disconnected" message
- **Empty**: Placeholder text "No messages yet" or "No transcript data"

### STT Service Integration

**Supported Integration Methods:**

1. **Webhook (Recommended):**
   - STT service POSTs transcript segments to `/api/context/transcript`
   - Simple, stateless, reliable
   - Works with any STT service that supports webhooks

2. **WebSocket:**
   - STT service connects to WebSocket endpoint
   - Real-time streaming of transcript data
   - Lower latency, higher complexity

3. **Manual Testing:**
   - Admin can POST transcript data via API for testing
   - Useful during development without real STT service

**Expected STT Webhook Format:**
```json
{
  "text": "So today we're going to build a web scraper",
  "timestamp": "2025-11-20T10:29:45Z",
  "confidence": 0.95,
  "speaker": "streamer",
  "is_final": true
}
```

### Security Considerations

**Context Data Privacy:**
- Chat messages may contain sensitive user information
- Implement data retention policies (auto-delete old context)
- Consider anonymization options for exported data
- Ensure snapshots are only accessible to authenticated admins

**Input Validation:**
- Validate all incoming chat messages and transcript segments
- Sanitize text before display to prevent XSS
- Limit message and transcript lengths to prevent DoS
- Rate limit context API endpoints

**Export Security:**
- Ensure exports don't include sensitive system information
- Validate export requests are from authenticated admins
- Log all export operations for audit trail

### Deployment Considerations

**Development Setup:**
```bash
# Activate Phase 1 virtual environment
source live-transaction-inspector/bin/activate

# Install any new dependencies (if added to requirements.txt)
pip install -r requirements.txt

# Run database migration
python -c "from repositories.context_repository import migrate_database; migrate_database('./data/transactions.db')"

# Run application (same as Phase 1)
python app.py
```

**Testing Without STT Service:**
```bash
# Use manual transcript injection for testing
curl -X POST http://localhost:5000/api/context/transcript \
  -H "Content-Type: application/json" \
  -d '{"text": "Test transcript", "timestamp": "2025-11-20T10:30:00Z"}'
```

**Production Considerations:**
- Monitor context buffer sizes and adjust limits as needed
- Implement snapshot cleanup job (delete snapshots older than retention period)
- Set up alerts for STT service disconnections
- Monitor WebSocket connection count and performance
- Consider Redis for context buffer if scaling beyond single instance

### Future Extensibility

This Phase 2 design establishes patterns that will support future phases:

**Phase 3 (Visual Presence):**
- Context can include emotion detection from chat sentiment
- Transcript can trigger mascot reactions based on keywords
- Memory Widget can show "AI is thinking about..." based on context

**Phase 4 (Proactive AI):**
- Context analysis can trigger proactive responses
- Memory Widget can show "AI noticed..." indicators
- Context patterns can inform decision-making logic

**Phase 5 (Advanced Automation):**
- Context can trigger automated events
- Memory Widget can show event triggers based on context
- Context patterns can be used in automation rules

The modular architecture ensures Phase 2 integrates seamlessly with Phase 1 while providing a foundation for future enhancements.
