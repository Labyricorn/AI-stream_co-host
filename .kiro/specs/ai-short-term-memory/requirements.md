# Requirements Document

## Introduction

The AI's Short-Term Memory Widget is a real-time visualization component for the admin dashboard that displays the current context being fed to the AI system. This feature makes the abstract concept of "AI context" tangible by showing exactly what information the AI has access to when generating responses. The widget displays two primary data streams: recent chat messages and live speech-to-text transcripts, providing complete transparency into the AI's "working memory."

## Glossary

- **Context Window**: The collection of recent messages and transcript data that is included in prompts sent to the AI
- **Live Chat Pane**: A scrolling display showing the most recent chat messages being fed into the AI's context
- **Live Transcript Pane**: A scrolling display showing the rolling text from speech-to-text services that the AI is currently processing
- **Context Snapshot**: A frozen capture of the exact context used for a specific AI response
- **Memory Widget**: The complete UI component containing both the Live Chat Pane and Live Transcript Pane
- **Context Flash**: A visual indicator that highlights when specific context was used to generate a response
- **STT Service**: Speech-to-text service that converts audio to text for AI processing
- **Context Entry**: A single message or transcript segment within the context window

## Requirements

### Requirement 1

**User Story:** As a stream administrator, I want to see the recent chat messages in the AI's context window, so that I can understand what information the AI has access to when responding.

#### Acceptance Criteria

1. WHEN the Memory Widget loads THEN the system SHALL display the last 15 chat messages in chronological order
2. WHEN a new chat message arrives THEN the system SHALL add it to the Live Chat Pane and remove the oldest message if the limit is exceeded
3. WHEN displaying chat messages THEN the system SHALL include the username, timestamp, and message content for each entry
4. WHEN the context window size changes THEN the system SHALL update the displayed message count accordingly
5. WHEN a chat message is used in an AI response THEN the system SHALL preserve the exact message text that was included in the prompt

### Requirement 2

**User Story:** As a stream administrator, I want to see the live speech-to-text transcript in the AI's context window, so that I can verify what spoken content the AI is processing.

#### Acceptance Criteria

1. WHEN the Memory Widget loads THEN the system SHALL display the current STT transcript buffer
2. WHEN new transcript text arrives from the STT Service THEN the system SHALL append it to the Live Transcript Pane
3. WHEN the transcript buffer exceeds the maximum size THEN the system SHALL remove the oldest text segments while maintaining readability
4. WHEN displaying transcript text THEN the system SHALL include timestamps for each segment
5. WHEN no STT Service is connected THEN the system SHALL display a clear status message indicating transcript data is unavailable

### Requirement 3

**User Story:** As a stream administrator, I want to see visual confirmation when context is used for AI responses, so that I can verify which specific information influenced the AI's output.

#### Acceptance Criteria

1. WHEN the AI generates a response using current context THEN the system SHALL trigger a Context Flash on the Memory Widget
2. WHEN a Context Flash occurs THEN the system SHALL visually highlight the entire widget for 2 seconds
3. WHEN a contextual command is executed THEN the system SHALL capture a Context Snapshot of the exact data used
4. WHEN viewing a transaction in the Live Transaction Inspector THEN the system SHALL provide a link to view the associated Context Snapshot
5. WHEN a Context Snapshot is viewed THEN the system SHALL display the frozen context exactly as it appeared when the response was generated

### Requirement 4

**User Story:** As a stream administrator, I want to configure the context window parameters, so that I can optimize the AI's memory for different streaming scenarios.

#### Acceptance Criteria

1. WHEN accessing widget settings THEN the system SHALL provide controls to adjust the chat message limit between 5 and 50 messages
2. WHEN accessing widget settings THEN the system SHALL provide controls to adjust the transcript buffer size between 500 and 5000 characters
3. WHEN context parameters are changed THEN the system SHALL apply the new limits immediately to the displayed content
4. WHEN context parameters are changed THEN the system SHALL persist the settings for future sessions
5. WHEN context parameters are changed THEN the system SHALL update the prompt assembly logic to use the new limits

### Requirement 5

**User Story:** As a stream administrator, I want to manually clear or refresh the context window, so that I can reset the AI's memory when needed.

#### Acceptance Criteria

1. WHEN the administrator clicks the "Clear Chat Context" button THEN the system SHALL remove all messages from the Live Chat Pane
2. WHEN the administrator clicks the "Clear Transcript Context" button THEN the system SHALL remove all text from the Live Transcript Pane
3. WHEN the administrator clicks the "Refresh Context" button THEN the system SHALL reload the current context from the backend
4. WHEN context is cleared THEN the system SHALL log the action with a timestamp
5. WHEN context is cleared THEN the system SHALL continue accepting new context entries normally

### Requirement 6

**User Story:** As a stream administrator, I want to filter and search within the context window, so that I can quickly locate specific information the AI has access to.

#### Acceptance Criteria

1. WHEN the administrator enters text in the chat search field THEN the system SHALL highlight matching messages in the Live Chat Pane
2. WHEN the administrator enters text in the transcript search field THEN the system SHALL highlight matching text in the Live Transcript Pane
3. WHEN search results are displayed THEN the system SHALL show a count of matches
4. WHEN the administrator clears the search field THEN the system SHALL remove all highlighting
5. WHEN no matches are found THEN the system SHALL display a message indicating no results

### Requirement 7

**User Story:** As a stream administrator, I want to export the current context window, so that I can analyze or share the AI's working memory for debugging purposes.

#### Acceptance Criteria

1. WHEN the administrator clicks the "Export Context" button THEN the system SHALL generate a JSON file containing all current context data
2. WHEN exporting context THEN the system SHALL include chat messages with full metadata
3. WHEN exporting context THEN the system SHALL include transcript text with timestamps
4. WHEN exporting context THEN the system SHALL include the current context window configuration
5. WHEN the export is complete THEN the system SHALL trigger a file download with a timestamped filename

### Requirement 8

**User Story:** As a developer, I want the Memory Widget to integrate with the existing prompt assembly system, so that the displayed context accurately reflects what is sent to the AI.

#### Acceptance Criteria

1. WHEN the prompt assembly system builds a prompt THEN the system SHALL use the exact context data displayed in the Memory Widget
2. WHEN context data is retrieved for prompt assembly THEN the system SHALL apply the same filtering and truncation rules shown in the widget
3. WHEN the Memory Widget updates THEN the system SHALL notify the prompt assembly system of context changes
4. WHEN a prompt is assembled THEN the system SHALL create a reference linking the prompt to the current context state
5. WHEN debugging a transaction THEN the system SHALL allow navigation from the prompt to the context that generated it
