# Implementation Plan

- [x] 1. Set up Phase 2 database schema and context data models





  - Create context_messages, context_transcripts, context_snapshots, and context_config tables
  - Implement database migration script to extend Phase 1 schema
  - Create ChatMessage, TranscriptSegment, ContextData, ContextSnapshot, and ContextConfig data models
  - Add context_snapshot_id and context_included fields to Transaction model
  - _Requirements: 1.1, 2.1, 3.3, 4.1_

- [x] 1.1 Write property test for buffer size constraint enforcement


  - **Property 3: Buffer size constraint enforcement**
  - **Validates: Requirements 1.1, 1.4**

- [x] 2. Implement Context Repository for data access





  - Implement save_chat_message and get_recent_chat_messages methods
  - Implement save_transcript_segment and get_recent_transcript methods
  - Implement create_snapshot and get_snapshot methods
  - Implement clear_chat_messages and clear_transcript_segments methods
  - Implement save_config and get_config methods
  - _Requirements: 1.1, 1.2, 2.1, 2.2, 3.3, 4.3, 5.1, 5.2_

- [x] 2.1 Write property test for configuration persistence round-trip


  - **Property 12: Configuration persistence round-trip**
  - **Validates: Requirements 4.4**

- [x] 2.2 Write property test for message preservation in snapshots


  - **Property 4: Message preservation in snapshots**
  - **Validates: Requirements 1.5**

- [x] 3. Implement Context Management Service





  - Implement add_chat_message with FIFO buffer logic
  - Implement add_transcript_segment with append and trim logic
  - Implement get_current_context to retrieve chat and transcript data
  - Implement create_snapshot for immutable context capture
  - Implement clear_chat_context and clear_transcript_context methods
  - Implement update_config and get_config methods
  - Add WebSocket event emission for context updates
  - _Requirements: 1.1, 1.2, 1.4, 2.1, 2.2, 2.3, 3.3, 4.3, 4.4, 5.1, 5.2, 5.4_

- [x] 3.1 Write property test for chat buffer FIFO behavior


  - **Property 1: Chat buffer FIFO behavior**
  - **Validates: Requirements 1.2**

- [x] 3.2 Write property test for transcript append behavior


  - **Property 5: Transcript append behavior**
  - **Validates: Requirements 2.2**

- [x] 3.3 Write property test for transcript buffer trimming


  - **Property 6: Transcript buffer trimming**
  - **Validates: Requirements 2.3**

- [x] 3.4 Write property test for context snapshot immutability


  - **Property 9: Context snapshot immutability**
  - **Validates: Requirements 3.3, 3.5, 8.4**

- [x] 3.5 Write property test for configuration immediate application


  - **Property 11: Configuration immediate application**
  - **Validates: Requirements 4.3**

- [x] 3.6 Write property test for chat context clearing


  - **Property 14: Chat context clearing**
  - **Validates: Requirements 5.1**

- [x] 3.7 Write property test for transcript context clearing


  - **Property 15: Transcript context clearing**
  - **Validates: Requirements 5.2**

- [x] 3.8 Write property test for post-clear functionality


  - **Property 18: Post-clear functionality**
  - **Validates: Requirements 5.5**

- [x] 4. Enhance Prompt Assembly Service with context integration





  - Modify assemble_prompt to request context from Context Service
  - Implement format_context_for_prompt to format context for Ollama
  - Create context snapshot during prompt assembly
  - Link snapshot ID to transaction record
  - Update prompt to include formatted context
  - _Requirements: 8.1, 8.2, 8.4, 8.5_

- [x] 4.1 Write property test for display-usage consistency


  - **Property 24: Display-usage consistency**
  - **Validates: Requirements 8.1, 8.2**

- [x] 4.2 Write property test for configuration affects prompt assembly


  - **Property 13: Configuration affects prompt assembly**
  - **Validates: Requirements 4.5**

- [x] 5. Implement STT Service Client





  - Create STTClient class with connection management
  - Implement start_listening and stop_listening methods
  - Implement health_check and get_status methods
  - Add automatic reconnection with exponential backoff
  - Forward received transcript segments to Context Service
  - Handle connection errors gracefully
  - _Requirements: 2.1, 2.2, 2.5_

- [x] 5.1 Write unit tests for STT client connection management


  - Test connection establishment and disconnection
  - Test reconnection logic with exponential backoff
  - Test health check functionality
  - _Requirements: 2.5_

- [x] 6. Create Context API routes





  - Implement GET /api/context/current endpoint
  - Implement GET /api/context/snapshot/<snapshot_id> endpoint
  - Implement POST /api/context/chat endpoint for manual message injection
  - Implement POST /api/context/transcript endpoint for STT webhook
  - Implement DELETE /api/context/chat endpoint for clearing chat
  - Implement DELETE /api/context/transcript endpoint for clearing transcript
  - Implement POST /api/context/refresh endpoint
  - Implement GET /api/context/config endpoint
  - Implement PUT /api/context/config endpoint with validation
  - Implement POST /api/context/export endpoint
  - _Requirements: 1.1, 2.1, 3.4, 4.1, 4.2, 5.1, 5.2, 5.3, 7.1_

- [x] 6.1 Write unit tests for context API endpoints


  - Test all endpoints with valid and invalid inputs
  - Test configuration validation
  - Test export functionality
  - _Requirements: 4.1, 4.2, 7.1_

- [x] 7. Implement Memory Widget frontend component





  - Create memory-widget.js module with MemoryWidget class
  - Implement initialize method to set up widget UI
  - Implement updateChatMessages to render Live Chat Pane
  - Implement updateTranscript to render Live Transcript Pane
  - Implement flashContext for 2-second highlight animation
  - Implement showSnapshot to display frozen context in modal
  - Implement exportContext to trigger download
  - Implement updateConfig to apply configuration changes
  - Add search functionality with highlightSearch and clearHighlights
  - _Requirements: 1.1, 1.3, 2.1, 2.4, 3.1, 3.2, 3.4, 3.5, 4.1, 6.1, 6.2, 6.4, 7.1_

- [x] 7.1 Write property test for message display completeness


  - **Property 2: Message display completeness**
  - **Validates: Requirements 1.3**

- [x] 7.2 Write property test for transcript segment timestamp presence


  - **Property 7: Transcript segment timestamp presence**
  - **Validates: Requirements 2.4**

- [x] 7.3 Write property test for chronological message ordering


  - **Property 28: Chronological message ordering**
  - **Validates: Requirements 1.1**

- [x] 8. Integrate Memory Widget with WebSocket for real-time updates





  - Subscribe to context_updated events in websocket.js
  - Subscribe to context_flash events
  - Subscribe to context_cleared events
  - Subscribe to context_config_updated events
  - Handle context updates by calling Memory Widget methods
  - Handle reconnection and state synchronization
  - _Requirements: 1.2, 1.4, 2.2, 3.1, 4.3, 5.3_

- [x] 8.1 Write property test for context update notification


  - **Property 25: Context update notification**
  - **Validates: Requirements 8.3**

- [x] 8.2 Write property test for context flash event emission


  - **Property 8: Context flash event emission**
  - **Validates: Requirements 3.1**

- [x] 9. Implement search and filter functionality in Memory Widget





  - Add search input fields for chat and transcript panes
  - Implement search highlighting logic
  - Implement match count display
  - Implement search clear functionality
  - Handle search across both panes independently
  - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5_

- [x] 9.1 Write property test for search highlighting correctness


  - **Property 19: Search highlighting correctness**
  - **Validates: Requirements 6.1, 6.2**

- [x] 9.2 Write property test for search match count accuracy


  - **Property 20: Search match count accuracy**
  - **Validates: Requirements 6.3**

- [x] 9.3 Write property test for search clear removes highlights


  - **Property 21: Search clear removes highlights**
  - **Validates: Requirements 6.4**

- [x] 10. Implement context export functionality





  - Create export service to generate JSON from current context
  - Include chat messages with full metadata
  - Include transcript segments with timestamps
  - Include current configuration
  - Generate timestamped filename
  - Trigger file download in browser
  - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5_

- [x] 10.1 Write property test for context export completeness


  - **Property 22: Context export completeness**
  - **Validates: Requirements 7.1, 7.2, 7.3, 7.4**

- [x] 10.2 Write property test for export filename timestamp


  - **Property 23: Export filename timestamp**
  - **Validates: Requirements 7.5**

- [-] 11. Integrate Memory Widget with Live Transaction Inspector



  - Add context snapshot link to transaction detail view
  - Implement navigation from transaction to snapshot
  - Display snapshot in modal when clicked
  - Show context_included indicator in transaction list
  - Highlight transactions that used context
  - _Requirements: 3.4, 3.5, 8.5_

- [x] 11.1 Write property test for transaction-snapshot linking



  - **Property 10: Transaction-snapshot linking**
  - **Validates: Requirements 3.4**

- [x] 11.2 Write property test for bidirectional context navigation





  - **Property 26: Bidirectional context navigation**
  - **Validates: Requirements 8.5**

- [x] 12. Add Memory Widget to admin dashboard layout





  - Update index.html to include Memory Widget container
  - Add CSS styles for Memory Widget layout and animations
  - Position widget below Live Transaction Inspector
  - Implement responsive design for different screen sizes
  - Add connection status indicators
  - _Requirements: 1.1, 2.1, 2.5_

- [x] 12.1 Write unit tests for Memory Widget UI rendering


  - Test widget initialization
  - Test message and transcript rendering
  - Test flash animation
  - Test search UI
  - _Requirements: 1.1, 2.1, 3.1_

- [x] 13. Implement configuration UI and validation





  - Add settings modal for Memory Widget configuration
  - Add sliders/inputs for chat message limit (5-50)
  - Add sliders/inputs for transcript char limit (500-5000)
  - Implement client-side validation
  - Implement server-side validation
  - Display validation errors
  - Apply configuration changes immediately
  - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5_

- [x] 13.1 Write unit tests for configuration validation


  - Test valid configuration ranges
  - Test invalid configuration rejection
  - Test boundary values
  - _Requirements: 4.1, 4.2_

- [x] 14. Implement context refresh functionality





  - Add refresh button to Memory Widget
  - Implement client-side refresh request
  - Implement server-side context retrieval
  - Update UI with refreshed data
  - Handle refresh errors gracefully
  - _Requirements: 5.3_

- [x] 14.1 Write property test for context refresh synchronization


  - **Property 16: Context refresh synchronization**
  - **Validates: Requirements 5.3**

- [x] 15. Implement clear operation logging




  - Add logging to clear_chat_context method
  - Add logging to clear_transcript_context method
  - Include timestamp and operation type in logs
  - Store logs in database or log file
  - Display recent clear operations in admin UI
  - _Requirements: 5.4_

- [x] 15.1 Write property test for clear operation logging


  - **Property 17: Clear operation logging**
  - **Validates: Requirements 5.4**

- [x] 16. Add STT service status monitoring





  - Display STT connection status in Memory Widget
  - Show "STT Service Disconnected" message when unavailable
  - Add manual reconnect button
  - Display last successful connection timestamp
  - Show connection health metrics
  - _Requirements: 2.5_

- [x] 16.1 Write unit tests for STT status display


  - Test connected state display
  - Test disconnected state display
  - Test reconnection UI
  - _Requirements: 2.5_

- [x] 17. Checkpoint - Ensure all tests pass




  - Ensure all tests pass, ask the user if questions arise.

- [ ] 18. Integration testing with Ollama and Streamer.bot
  - Test end-to-end flow: chat message → context → prompt → AI response
  - Test context snapshot creation during real transactions
  - Test context flash when AI uses context
  - Test STT integration if service is available
  - Verify Memory Widget updates in real-time during live transactions
  - _Requirements: 1.1, 1.2, 2.1, 2.2, 3.1, 3.3, 8.1, 8.2_

- [ ] 18.1 Write integration tests for context flow
  - Test complete context pipeline
  - Test WebSocket event propagation
  - Test snapshot creation and retrieval
  - _Requirements: 8.1, 8.2, 8.4_

- [ ] 19. Performance optimization and testing
  - Test with high-frequency message ingestion
  - Test with large transcript buffers
  - Optimize database queries for context retrieval
  - Test WebSocket performance with multiple clients
  - Measure and optimize context update latency
  - _Requirements: 1.2, 2.2_

- [ ] 19.1 Write performance tests
  - Test load handling (100+ messages/second)
  - Test large buffer management
  - Test concurrent snapshot creation
  - _Requirements: 1.2, 2.2_

- [ ] 20. Documentation and user guide
  - Document Memory Widget features and usage
  - Document context configuration options
  - Document STT service integration
  - Document export format and usage
  - Update README with Phase 2 setup instructions
  - _Requirements: All_

- [ ] 21. Final checkpoint - Verify all functionality
  - Ensure all tests pass, ask the user if questions arise.
