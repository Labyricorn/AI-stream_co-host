/**
 * Memory Widget Component
 * Displays AI's short-term memory: chat messages and transcript
 */

class MemoryWidget {
    constructor(containerId) {
        this.containerId = containerId;
        this.container = null;
        this.chatPane = null;
        this.transcriptPane = null;
        this.chatMessages = [];
        this.transcriptSegments = [];
        this.transcriptText = '';
        this.config = {
            chat_message_limit: 15,
            transcript_char_limit: 2000
        };
        this.isFlashing = false;
        this.searchHighlights = {
            chat: [],
            transcript: []
        };
        this.sttStatus = {
            is_configured: false,
            is_listening: false,
            is_healthy: false,
            last_connection_time: null,
            last_error: null
        };
        this.sttStatusCheckInterval = null;
    }

    /**
     * Initialize the Memory Widget
     */
    initialize() {
        console.log('Initializing Memory Widget...');
        
        this.container = document.getElementById(this.containerId);
        if (!this.container) {
            console.error(`Memory Widget container '${this.containerId}' not found`);
            return;
        }
        
        // Create widget structure
        this.createWidgetStructure();
        
        // Set up event listeners
        this.setupEventListeners();
        
        // Fetch initial context data
        this.fetchCurrentContext();
        
        // Fetch initial STT status
        this.fetchSTTStatus();
        
        // Start periodic STT status checking (every 30 seconds)
        this.sttStatusCheckInterval = setInterval(() => {
            this.fetchSTTStatus();
        }, 30000);
        
        console.log('Memory Widget initialized');
    }

    /**
     * Create the widget HTML structure
     */
    createWidgetStructure() {
        this.container.innerHTML = `
            <div class="memory-widget">
                <div class="memory-widget-header">
                    <h2 class="memory-widget-title">AI's Short-Term Memory</h2>
                    <div class="memory-widget-controls">
                        <button id="memoryRefreshBtn" class="btn btn-icon" title="Refresh context">
                            🔄
                        </button>
                        <button id="memoryExportBtn" class="btn btn-icon" title="Export context">
                            💾
                        </button>
                        <button id="memorySettingsBtn" class="btn btn-icon" title="Settings">
                            ⚙️
                        </button>
                    </div>
                </div>
                
                <div class="memory-widget-content">
                    <!-- Live Chat Pane -->
                    <div class="memory-pane chat-pane">
                        <div class="pane-header">
                            <h3 class="pane-title">Live Chat (<span id="chatMessageCount">0</span> messages)</h3>
                            <div class="search-container">
                                <input 
                                    type="text" 
                                    id="chatSearchInput" 
                                    class="search-input" 
                                    placeholder="🔍 Search chat..."
                                >
                                <span id="chatSearchCount" class="search-count"></span>
                            </div>
                        </div>
                        <div class="pane-content" id="chatPaneContent">
                            <div class="empty-state">No messages yet</div>
                        </div>
                        <div class="pane-footer">
                            <button id="clearChatBtn" class="btn btn-sm btn-secondary">Clear Chat</button>
                        </div>
                    </div>
                    
                    <!-- Live Transcript Pane -->
                    <div class="memory-pane transcript-pane">
                        <div class="pane-header">
                            <h3 class="pane-title">Live Transcript (<span id="transcriptCharCount">0</span> / <span id="transcriptCharLimit">2000</span> chars)</h3>
                            <div class="search-container">
                                <input 
                                    type="text" 
                                    id="transcriptSearchInput" 
                                    class="search-input" 
                                    placeholder="🔍 Search transcript..."
                                >
                                <span id="transcriptSearchCount" class="search-count"></span>
                            </div>
                        </div>
                        <div id="sttStatusBanner" class="stt-status-banner" hidden>
                            <span id="sttStatusIcon" class="stt-status-icon">⚠️</span>
                            <span id="sttStatusMessage" class="stt-status-message">STT Service Disconnected</span>
                            <button id="sttReconnectBtn" class="btn btn-sm btn-secondary" hidden>Reconnect</button>
                        </div>
                        <div class="pane-content" id="transcriptPaneContent">
                            <div class="empty-state">No transcript data</div>
                        </div>
                        <div class="pane-footer">
                            <button id="clearTranscriptBtn" class="btn btn-sm btn-secondary">Clear Transcript</button>
                            <span id="sttConnectionStatus" class="stt-connection-status"></span>
                        </div>
                    </div>
                </div>
            </div>
            
            <!-- Snapshot Modal (Hidden) -->
            <div id="snapshotModal" class="modal" hidden>
                <div class="modal-content">
                    <div class="modal-header">
                        <h3>Context Snapshot</h3>
                        <button class="modal-close" id="closeSnapshotModal">×</button>
                    </div>
                    <div class="modal-body" id="snapshotModalBody">
                        <!-- Snapshot content will be inserted here -->
                    </div>
                </div>
            </div>
            
            <!-- Settings Modal (Hidden) -->
            <div id="settingsModal" class="modal" hidden>
                <div class="modal-content">
                    <div class="modal-header">
                        <h3>Memory Widget Settings</h3>
                        <button class="modal-close" id="closeSettingsModal">×</button>
                    </div>
                    <div class="modal-body" id="settingsModalBody">
                        <form id="settingsForm">
                            <div class="settings-section">
                                <h4>Context Window Configuration</h4>
                                <p class="settings-description">
                                    Adjust the size of the AI's working memory. Changes apply immediately.
                                </p>
                                
                                <div class="form-group">
                                    <label for="chatMessageLimit" class="form-label">
                                        Chat Message Limit
                                        <span class="form-hint">(5-50 messages)</span>
                                    </label>
                                    <div class="slider-container">
                                        <input 
                                            type="range" 
                                            id="chatMessageLimit" 
                                            name="chatMessageLimit"
                                            min="5" 
                                            max="50" 
                                            value="15"
                                            class="slider"
                                        >
                                        <input 
                                            type="number" 
                                            id="chatMessageLimitValue" 
                                            min="5" 
                                            max="50" 
                                            value="15"
                                            class="slider-value-input"
                                        >
                                    </div>
                                    <div class="form-error" id="chatLimitError"></div>
                                </div>
                                
                                <div class="form-group">
                                    <label for="transcriptCharLimit" class="form-label">
                                        Transcript Character Limit
                                        <span class="form-hint">(500-5000 characters)</span>
                                    </label>
                                    <div class="slider-container">
                                        <input 
                                            type="range" 
                                            id="transcriptCharLimit" 
                                            name="transcriptCharLimit"
                                            min="500" 
                                            max="5000" 
                                            step="100"
                                            value="2000"
                                            class="slider"
                                        >
                                        <input 
                                            type="number" 
                                            id="transcriptCharLimitValue" 
                                            min="500" 
                                            max="5000" 
                                            step="100"
                                            value="2000"
                                            class="slider-value-input"
                                        >
                                    </div>
                                    <div class="form-error" id="transcriptLimitError"></div>
                                </div>
                            </div>
                            
                            <div class="modal-footer">
                                <button type="button" id="cancelSettingsBtn" class="btn btn-secondary">
                                    Cancel
                                </button>
                                <button type="submit" id="saveSettingsBtn" class="btn btn-primary">
                                    Save Changes
                                </button>
                            </div>
                        </form>
                    </div>
                </div>
            </div>
        `;
        
        // Store references to key elements
        this.chatPane = document.getElementById('chatPaneContent');
        this.transcriptPane = document.getElementById('transcriptPaneContent');
    }

    /**
     * Set up event listeners for controls
     */
    setupEventListeners() {
        // Refresh button
        const refreshBtn = document.getElementById('memoryRefreshBtn');
        if (refreshBtn) {
            refreshBtn.addEventListener('click', () => this.fetchCurrentContext(true));
        }
        
        // Export button
        const exportBtn = document.getElementById('memoryExportBtn');
        if (exportBtn) {
            exportBtn.addEventListener('click', () => this.exportContext());
        }
        
        // Settings button
        const settingsBtn = document.getElementById('memorySettingsBtn');
        if (settingsBtn) {
            settingsBtn.addEventListener('click', () => this.openSettingsModal());
        }
        
        // Clear chat button
        const clearChatBtn = document.getElementById('clearChatBtn');
        if (clearChatBtn) {
            clearChatBtn.addEventListener('click', () => this.clearChatContext());
        }
        
        // Clear transcript button
        const clearTranscriptBtn = document.getElementById('clearTranscriptBtn');
        if (clearTranscriptBtn) {
            clearTranscriptBtn.addEventListener('click', () => this.clearTranscriptContext());
        }
        
        // STT reconnect button
        const sttReconnectBtn = document.getElementById('sttReconnectBtn');
        if (sttReconnectBtn) {
            sttReconnectBtn.addEventListener('click', () => this.reconnectSTT());
        }
        
        // Search inputs
        const chatSearchInput = document.getElementById('chatSearchInput');
        if (chatSearchInput) {
            chatSearchInput.addEventListener('input', (e) => {
                this.highlightSearch('chat', e.target.value);
            });
        }
        
        const transcriptSearchInput = document.getElementById('transcriptSearchInput');
        if (transcriptSearchInput) {
            transcriptSearchInput.addEventListener('input', (e) => {
                this.highlightSearch('transcript', e.target.value);
            });
        }
        
        // Snapshot modal close
        const closeSnapshotModal = document.getElementById('closeSnapshotModal');
        if (closeSnapshotModal) {
            closeSnapshotModal.addEventListener('click', () => {
                document.getElementById('snapshotModal').setAttribute('hidden', '');
            });
        }
        
        // Settings modal close
        const closeSettingsModal = document.getElementById('closeSettingsModal');
        if (closeSettingsModal) {
            closeSettingsModal.addEventListener('click', () => this.closeSettingsModal());
        }
        
        // Settings form cancel button
        const cancelSettingsBtn = document.getElementById('cancelSettingsBtn');
        if (cancelSettingsBtn) {
            cancelSettingsBtn.addEventListener('click', () => this.closeSettingsModal());
        }
        
        // Settings form submit
        const settingsForm = document.getElementById('settingsForm');
        if (settingsForm) {
            settingsForm.addEventListener('submit', (e) => {
                e.preventDefault();
                this.saveSettings();
            });
        }
        
        // Sync slider and number input for chat message limit
        const chatSlider = document.getElementById('chatMessageLimit');
        const chatValue = document.getElementById('chatMessageLimitValue');
        if (chatSlider && chatValue) {
            chatSlider.addEventListener('input', (e) => {
                chatValue.value = e.target.value;
                this.validateChatLimit(parseInt(e.target.value));
            });
            chatValue.addEventListener('input', (e) => {
                const value = parseInt(e.target.value);
                if (!isNaN(value)) {
                    chatSlider.value = value;
                    this.validateChatLimit(value);
                }
            });
        }
        
        // Sync slider and number input for transcript char limit
        const transcriptSlider = document.getElementById('transcriptCharLimit');
        const transcriptValue = document.getElementById('transcriptCharLimitValue');
        if (transcriptSlider && transcriptValue) {
            transcriptSlider.addEventListener('input', (e) => {
                transcriptValue.value = e.target.value;
                this.validateTranscriptLimit(parseInt(e.target.value));
            });
            transcriptValue.addEventListener('input', (e) => {
                const value = parseInt(e.target.value);
                if (!isNaN(value)) {
                    transcriptSlider.value = value;
                    this.validateTranscriptLimit(value);
                }
            });
        }
    }

    /**
     * Fetch current context from API
     * @param {boolean} showFeedback - Whether to show loading/success feedback
     */
    async fetchCurrentContext(showFeedback = false) {
        const refreshBtn = document.getElementById('memoryRefreshBtn');
        
        try {
            // Show loading state
            if (showFeedback && refreshBtn) {
                refreshBtn.disabled = true;
                refreshBtn.textContent = '⏳';
                refreshBtn.classList.add('loading');
            }
            
            const response = await fetch('/api/context/current');
            
            if (!response.ok) {
                throw new Error(`Failed to fetch context: ${response.status}`);
            }
            
            const data = await response.json();
            
            if (data.success) {
                // Update chat messages
                if (data.context.chat_messages) {
                    this.updateChatMessages(data.context.chat_messages);
                }
                
                // Update transcript
                if (data.context.transcript) {
                    this.updateTranscript(data.context.transcript);
                }
                
                // Update config
                if (data.context.config) {
                    this.config = data.context.config;
                    this.updateConfigDisplay();
                }
                
                // Show success feedback
                if (showFeedback) {
                    if (typeof utils !== 'undefined' && utils.showSuccessNotification) {
                        utils.showSuccessNotification('Context refreshed successfully');
                    }
                }
            }
        } catch (error) {
            console.error('Failed to fetch current context:', error);
            if (typeof utils !== 'undefined' && utils.showErrorNotification) {
                utils.showErrorNotification('Failed to refresh context: ' + error.message);
            }
        } finally {
            // Restore button state
            if (showFeedback && refreshBtn) {
                refreshBtn.disabled = false;
                refreshBtn.textContent = '🔄';
                refreshBtn.classList.remove('loading');
            }
        }
    }

    /**
     * Update chat messages display
     * @param {Array} messages - Array of chat message objects
     */
    updateChatMessages(messages) {
        this.chatMessages = messages || [];
        
        // Update count
        const countElement = document.getElementById('chatMessageCount');
        if (countElement) {
            countElement.textContent = this.chatMessages.length;
        }
        
        // Render messages
        if (this.chatMessages.length === 0) {
            this.chatPane.innerHTML = '<div class="empty-state">No messages yet</div>';
            return;
        }
        
        // Sort messages chronologically (oldest to newest)
        const sortedMessages = [...this.chatMessages].sort((a, b) => {
            return new Date(a.timestamp) - new Date(b.timestamp);
        });
        
        // Build HTML
        const messagesHtml = sortedMessages.map(msg => this.renderChatMessage(msg)).join('');
        this.chatPane.innerHTML = messagesHtml;
        
        // Scroll to bottom
        this.chatPane.scrollTop = this.chatPane.scrollHeight;
    }

    /**
     * Render a single chat message
     * @param {Object} message - Chat message object
     * @returns {string} HTML string
     */
    renderChatMessage(message) {
        const username = this.escapeHtml(message.username || 'Unknown');
        const messageText = this.escapeHtml(message.message || '');
        const timestamp = this.formatTimestamp(message.timestamp);
        
        return `
            <div class="chat-message" data-message-id="${message.id}">
                <div class="chat-message-header">
                    <span class="chat-username">${username}</span>
                    <span class="chat-timestamp">${timestamp}</span>
                </div>
                <div class="chat-message-content">${messageText}</div>
            </div>
        `;
    }

    /**
     * Update transcript display
     * @param {Object} transcript - Transcript object with text and segments
     */
    updateTranscript(transcript) {
        if (!transcript) {
            this.transcriptText = '';
            this.transcriptSegments = [];
        } else {
            this.transcriptText = transcript.text || '';
            this.transcriptSegments = transcript.segments || [];
        }
        
        // Update char count
        const charCountElement = document.getElementById('transcriptCharCount');
        if (charCountElement) {
            charCountElement.textContent = this.transcriptText.length;
        }
        
        // Render transcript
        if (this.transcriptSegments.length === 0) {
            this.transcriptPane.innerHTML = '<div class="empty-state">No transcript data</div>';
            return;
        }
        
        // Build HTML with timestamps
        const transcriptHtml = this.transcriptSegments.map(segment => 
            this.renderTranscriptSegment(segment)
        ).join('');
        
        this.transcriptPane.innerHTML = transcriptHtml;
        
        // Scroll to bottom
        this.transcriptPane.scrollTop = this.transcriptPane.scrollHeight;
    }

    /**
     * Render a transcript segment
     * @param {Object} segment - Transcript segment object
     * @returns {string} HTML string
     */
    renderTranscriptSegment(segment) {
        const text = this.escapeHtml(segment.text || '');
        const timestamp = this.formatTimestamp(segment.timestamp);
        
        return `
            <div class="transcript-segment" data-segment-id="${segment.id}">
                <span class="transcript-timestamp">${timestamp}</span>
                <span class="transcript-text">${text}</span>
            </div>
        `;
    }

    /**
     * Flash the widget to indicate context was used
     */
    flashContext() {
        if (this.isFlashing) return;
        
        this.isFlashing = true;
        const widget = this.container.querySelector('.memory-widget');
        
        if (widget) {
            widget.classList.add('flashing');
            
            // Remove flash after 2 seconds
            setTimeout(() => {
                widget.classList.remove('flashing');
                this.isFlashing = false;
            }, 2000);
        }
    }

    /**
     * Show a context snapshot in modal
     * @param {string} snapshotId - Snapshot ID to display
     */
    async showSnapshot(snapshotId) {
        try {
            const response = await fetch(`/api/context/snapshot/${snapshotId}`);
            
            if (!response.ok) {
                throw new Error(`Failed to fetch snapshot: ${response.status}`);
            }
            
            const data = await response.json();
            
            if (data.success && data.snapshot) {
                this.renderSnapshotModal(data.snapshot);
            }
        } catch (error) {
            console.error('Failed to fetch snapshot:', error);
            if (typeof utils !== 'undefined' && utils.showErrorNotification) {
                utils.showErrorNotification('Failed to load snapshot');
            }
        }
    }

    /**
     * Render snapshot in modal
     * @param {Object} snapshot - Snapshot object
     */
    renderSnapshotModal(snapshot) {
        const modal = document.getElementById('snapshotModal');
        const modalBody = document.getElementById('snapshotModalBody');
        
        if (!modal || !modalBody) return;
        
        // Build snapshot HTML
        const chatHtml = snapshot.chat_messages.map(msg => this.renderChatMessage(msg)).join('');
        const transcriptHtml = snapshot.transcript_segments.map(seg => 
            this.renderTranscriptSegment(seg)
        ).join('');
        
        modalBody.innerHTML = `
            <div class="snapshot-info">
                <p><strong>Snapshot ID:</strong> ${this.escapeHtml(snapshot.id)}</p>
                <p><strong>Transaction ID:</strong> ${this.escapeHtml(snapshot.transaction_id)}</p>
                <p><strong>Created:</strong> ${this.formatTimestamp(snapshot.created_at)}</p>
            </div>
            
            <div class="snapshot-section">
                <h4>Chat Messages (${snapshot.chat_messages.length})</h4>
                <div class="snapshot-chat">
                    ${chatHtml || '<p>No messages</p>'}
                </div>
            </div>
            
            <div class="snapshot-section">
                <h4>Transcript (${snapshot.transcript_text.length} chars)</h4>
                <div class="snapshot-transcript">
                    ${transcriptHtml || '<p>No transcript</p>'}
                </div>
            </div>
        `;
        
        // Show modal
        modal.removeAttribute('hidden');
    }

    /**
     * Export current context as JSON
     */
    async exportContext() {
        try {
            const response = await fetch('/api/context/export', {
                method: 'POST'
            });
            
            if (!response.ok) {
                throw new Error(`Export failed: ${response.status}`);
            }
            
            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `context-export-${new Date().toISOString()}.json`;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            window.URL.revokeObjectURL(url);
            
            if (typeof utils !== 'undefined' && utils.showSuccessNotification) {
                utils.showSuccessNotification('Context exported successfully');
            }
        } catch (error) {
            console.error('Failed to export context:', error);
            if (typeof utils !== 'undefined' && utils.showErrorNotification) {
                utils.showErrorNotification('Failed to export context');
            }
        }
    }

    /**
     * Update configuration
     * @param {Object} config - New configuration object
     */
    updateConfig(config) {
        this.config = config;
        this.updateConfigDisplay();
        
        // Re-fetch context to apply new limits
        this.fetchCurrentContext();
    }

    /**
     * Update config display elements
     */
    updateConfigDisplay() {
        const limitElement = document.getElementById('transcriptCharLimit');
        if (limitElement) {
            limitElement.textContent = this.config.transcript_char_limit;
        }
    }

    /**
     * Highlight search matches
     * @param {string} pane - 'chat' or 'transcript'
     * @param {string} query - Search query
     */
    highlightSearch(pane, query) {
        // Clear previous highlights
        this.clearHighlights(pane);
        
        // Get the count display element
        const countElement = document.getElementById(
            pane === 'chat' ? 'chatSearchCount' : 'transcriptSearchCount'
        );
        
        if (!query || query.trim() === '') {
            // Clear count display
            if (countElement) {
                countElement.textContent = '';
            }
            return;
        }
        
        const content = pane === 'chat' ? this.chatPane : this.transcriptPane;
        if (!content) return;
        
        const elements = pane === 'chat' 
            ? content.querySelectorAll('.chat-message-content')
            : content.querySelectorAll('.transcript-text');
        
        let matchCount = 0;
        const queryLower = query.toLowerCase();
        
        elements.forEach(element => {
            const text = element.textContent;
            const textLower = text.toLowerCase();
            
            if (textLower.includes(queryLower)) {
                // Highlight the match
                const regex = new RegExp(`(${this.escapeRegex(query)})`, 'gi');
                const highlightedText = text.replace(regex, '<mark>$1</mark>');
                element.innerHTML = highlightedText;
                matchCount++;
            }
        });
        
        // Store match count
        this.searchHighlights[pane] = { query, matchCount };
        
        // Display match count
        if (countElement) {
            if (matchCount === 0) {
                countElement.textContent = 'No matches found';
                countElement.className = 'search-count no-matches';
            } else {
                countElement.textContent = `${matchCount} match${matchCount !== 1 ? 'es' : ''}`;
                countElement.className = 'search-count has-matches';
            }
        }
        
        console.log(`Found ${matchCount} matches for "${query}" in ${pane}`);
    }

    /**
     * Clear search highlights
     * @param {string} pane - 'chat' or 'transcript'
     */
    clearHighlights(pane) {
        const content = pane === 'chat' ? this.chatPane : this.transcriptPane;
        if (!content) return;
        
        // Remove all <mark> tags
        const marks = content.querySelectorAll('mark');
        marks.forEach(mark => {
            const parent = mark.parentNode;
            parent.replaceChild(document.createTextNode(mark.textContent), mark);
            parent.normalize();
        });
        
        // Clear the search count display
        const countElement = document.getElementById(
            pane === 'chat' ? 'chatSearchCount' : 'transcriptSearchCount'
        );
        if (countElement) {
            countElement.textContent = '';
            countElement.className = 'search-count';
        }
        
        this.searchHighlights[pane] = [];
    }

    /**
     * Clear chat context
     */
    async clearChatContext() {
        try {
            const response = await fetch('/api/context/chat', {
                method: 'DELETE'
            });
            
            if (!response.ok) {
                throw new Error(`Failed to clear chat: ${response.status}`);
            }
            
            // Clear local state
            this.chatMessages = [];
            this.updateChatMessages([]);
            
            if (typeof utils !== 'undefined' && utils.showSuccessNotification) {
                utils.showSuccessNotification('Chat context cleared');
            }
        } catch (error) {
            console.error('Failed to clear chat context:', error);
            if (typeof utils !== 'undefined' && utils.showErrorNotification) {
                utils.showErrorNotification('Failed to clear chat context');
            }
        }
    }

    /**
     * Clear transcript context
     */
    async clearTranscriptContext() {
        try {
            const response = await fetch('/api/context/transcript', {
                method: 'DELETE'
            });
            
            if (!response.ok) {
                throw new Error(`Failed to clear transcript: ${response.status}`);
            }
            
            // Clear local state
            this.transcriptText = '';
            this.transcriptSegments = [];
            this.updateTranscript(null);
            
            if (typeof utils !== 'undefined' && utils.showSuccessNotification) {
                utils.showSuccessNotification('Transcript context cleared');
            }
        } catch (error) {
            console.error('Failed to clear transcript context:', error);
            if (typeof utils !== 'undefined' && utils.showErrorNotification) {
                utils.showErrorNotification('Failed to clear transcript context');
            }
        }
    }

    /**
     * Open settings modal
     */
    openSettingsModal() {
        const modal = document.getElementById('settingsModal');
        if (!modal) return;
        
        // Load current configuration into form
        const chatSlider = document.getElementById('chatMessageLimit');
        const chatValue = document.getElementById('chatMessageLimitValue');
        const transcriptSlider = document.getElementById('transcriptCharLimit');
        const transcriptValue = document.getElementById('transcriptCharLimitValue');
        
        if (chatSlider && chatValue) {
            chatSlider.value = this.config.chat_message_limit;
            chatValue.value = this.config.chat_message_limit;
        }
        
        if (transcriptSlider && transcriptValue) {
            transcriptSlider.value = this.config.transcript_char_limit;
            transcriptValue.value = this.config.transcript_char_limit;
        }
        
        // Clear any previous errors
        this.clearValidationErrors();
        
        // Show modal
        modal.removeAttribute('hidden');
    }

    /**
     * Close settings modal
     */
    closeSettingsModal() {
        const modal = document.getElementById('settingsModal');
        if (modal) {
            modal.setAttribute('hidden', '');
        }
        
        // Clear validation errors
        this.clearValidationErrors();
    }

    /**
     * Validate chat message limit
     * @param {number} value - Chat message limit value
     * @returns {boolean} Whether the value is valid
     */
    validateChatLimit(value) {
        const errorElement = document.getElementById('chatLimitError');
        if (!errorElement) return true;
        
        if (value < 5 || value > 50) {
            errorElement.textContent = 'Chat message limit must be between 5 and 50';
            errorElement.style.display = 'block';
            return false;
        }
        
        errorElement.textContent = '';
        errorElement.style.display = 'none';
        return true;
    }

    /**
     * Validate transcript character limit
     * @param {number} value - Transcript character limit value
     * @returns {boolean} Whether the value is valid
     */
    validateTranscriptLimit(value) {
        const errorElement = document.getElementById('transcriptLimitError');
        if (!errorElement) return true;
        
        if (value < 500 || value > 5000) {
            errorElement.textContent = 'Transcript character limit must be between 500 and 5000';
            errorElement.style.display = 'block';
            return false;
        }
        
        errorElement.textContent = '';
        errorElement.style.display = 'none';
        return true;
    }

    /**
     * Clear all validation errors
     */
    clearValidationErrors() {
        const chatError = document.getElementById('chatLimitError');
        const transcriptError = document.getElementById('transcriptLimitError');
        
        if (chatError) {
            chatError.textContent = '';
            chatError.style.display = 'none';
        }
        
        if (transcriptError) {
            transcriptError.textContent = '';
            transcriptError.style.display = 'none';
        }
    }

    /**
     * Save settings
     */
    async saveSettings() {
        const chatLimit = parseInt(document.getElementById('chatMessageLimitValue').value);
        const transcriptLimit = parseInt(document.getElementById('transcriptCharLimitValue').value);
        
        // Client-side validation
        const chatValid = this.validateChatLimit(chatLimit);
        const transcriptValid = this.validateTranscriptLimit(transcriptLimit);
        
        if (!chatValid || !transcriptValid) {
            return;
        }
        
        try {
            // Send configuration update to server
            const response = await fetch('/api/context/config', {
                method: 'PUT',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    chat_message_limit: chatLimit,
                    transcript_char_limit: transcriptLimit
                })
            });
            
            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(errorData.error?.message || 'Failed to update configuration');
            }
            
            const data = await response.json();
            
            if (data.success) {
                // Update local config
                this.updateConfig(data.config);
                
                // Close modal
                this.closeSettingsModal();
                
                // Show success notification
                if (typeof utils !== 'undefined' && utils.showSuccessNotification) {
                    utils.showSuccessNotification('Settings saved successfully');
                }
                
                console.log('Configuration updated:', data.config);
            }
        } catch (error) {
            console.error('Failed to save settings:', error);
            
            // Display server-side validation error
            if (error.message.includes('chat_message_limit')) {
                const chatError = document.getElementById('chatLimitError');
                if (chatError) {
                    chatError.textContent = error.message;
                    chatError.style.display = 'block';
                }
            } else if (error.message.includes('transcript_char_limit')) {
                const transcriptError = document.getElementById('transcriptLimitError');
                if (transcriptError) {
                    transcriptError.textContent = error.message;
                    transcriptError.style.display = 'block';
                }
            }
            
            if (typeof utils !== 'undefined' && utils.showErrorNotification) {
                utils.showErrorNotification('Failed to save settings: ' + error.message);
            }
        }
    }

    // ============================================
    // STT Status Monitoring
    // ============================================

    /**
     * Fetch STT service status
     */
    async fetchSTTStatus() {
        try {
            const response = await fetch('/api/context/stt/status');
            
            if (!response.ok) {
                throw new Error(`Failed to fetch STT status: ${response.status}`);
            }
            
            const data = await response.json();
            
            if (data.success && data.status) {
                this.updateSTTStatus(data.status);
            }
        } catch (error) {
            console.error('Failed to fetch STT status:', error);
            // Don't show error notification for status checks
        }
    }

    /**
     * Update STT status display
     * @param {Object} status - STT status object
     */
    updateSTTStatus(status) {
        this.sttStatus = status;
        
        const banner = document.getElementById('sttStatusBanner');
        const icon = document.getElementById('sttStatusIcon');
        const message = document.getElementById('sttStatusMessage');
        const reconnectBtn = document.getElementById('sttReconnectBtn');
        const connectionStatus = document.getElementById('sttConnectionStatus');
        
        if (!banner || !icon || !message || !reconnectBtn || !connectionStatus) {
            return;
        }
        
        // Update connection status in footer
        if (status.is_configured) {
            if (status.is_listening && status.is_healthy) {
                // Connected and healthy
                connectionStatus.textContent = '🟢 STT Connected';
                connectionStatus.className = 'stt-connection-status connected';
                banner.setAttribute('hidden', '');
                
                // Update last connection time if available
                if (status.last_connection_time) {
                    const lastConnected = new Date(status.last_connection_time);
                    connectionStatus.title = `Last connected: ${lastConnected.toLocaleString()}`;
                }
            } else if (status.is_listening && !status.is_healthy) {
                // Listening but unhealthy
                connectionStatus.textContent = '🟡 STT Degraded';
                connectionStatus.className = 'stt-connection-status degraded';
                
                // Show warning banner
                banner.removeAttribute('hidden');
                banner.className = 'stt-status-banner warning';
                icon.textContent = '⚠️';
                message.textContent = status.message || 'STT service health check failed';
                reconnectBtn.removeAttribute('hidden');
            } else {
                // Disconnected
                connectionStatus.textContent = '🔴 STT Disconnected';
                connectionStatus.className = 'stt-connection-status disconnected';
                
                // Show error banner
                banner.removeAttribute('hidden');
                banner.className = 'stt-status-banner error';
                icon.textContent = '❌';
                message.textContent = status.message || 'STT Service Disconnected';
                reconnectBtn.removeAttribute('hidden');
                
                // Show last error if available
                if (status.last_error) {
                    connectionStatus.title = `Error: ${status.last_error}`;
                }
            }
        } else {
            // Not configured
            connectionStatus.textContent = '⚪ STT Not Configured';
            connectionStatus.className = 'stt-connection-status not-configured';
            connectionStatus.title = 'STT service is not configured. Transcript features are unavailable.';
            
            // Show info banner
            banner.removeAttribute('hidden');
            banner.className = 'stt-status-banner info';
            icon.textContent = 'ℹ️';
            message.textContent = 'STT service not configured';
            reconnectBtn.setAttribute('hidden', '');
        }
    }

    /**
     * Manually reconnect to STT service
     */
    async reconnectSTT() {
        const reconnectBtn = document.getElementById('sttReconnectBtn');
        const message = document.getElementById('sttStatusMessage');
        
        try {
            // Disable button and show loading state
            if (reconnectBtn) {
                reconnectBtn.disabled = true;
                reconnectBtn.textContent = 'Reconnecting...';
            }
            
            if (message) {
                message.textContent = 'Attempting to reconnect...';
            }
            
            const response = await fetch('/api/context/stt/reconnect', {
                method: 'POST'
            });
            
            const data = await response.json();
            
            if (response.ok && data.success) {
                // Reconnection successful
                if (typeof utils !== 'undefined' && utils.showSuccessNotification) {
                    utils.showSuccessNotification('STT service reconnected successfully');
                }
                
                // Update status immediately
                if (data.status) {
                    this.updateSTTStatus(data.status);
                } else {
                    // Fetch fresh status
                    await this.fetchSTTStatus();
                }
            } else {
                // Reconnection failed
                throw new Error(data.error?.message || 'Reconnection failed');
            }
        } catch (error) {
            console.error('Failed to reconnect STT service:', error);
            
            if (typeof utils !== 'undefined' && utils.showErrorNotification) {
                utils.showErrorNotification('Failed to reconnect: ' + error.message);
            }
            
            // Update status to show error
            await this.fetchSTTStatus();
        } finally {
            // Restore button state
            if (reconnectBtn) {
                reconnectBtn.disabled = false;
                reconnectBtn.textContent = 'Reconnect';
            }
        }
    }

    // ============================================
    // Utility Functions
    // ============================================

    /**
     * Format timestamp to readable string
     * @param {string} timestamp - ISO timestamp
     * @returns {string} Formatted timestamp
     */
    formatTimestamp(timestamp) {
        if (!timestamp) return '';
        
        try {
            const date = new Date(timestamp);
            return date.toLocaleTimeString('en-US', {
                hour: '2-digit',
                minute: '2-digit',
                second: '2-digit'
            });
        } catch (error) {
            console.error('Error formatting timestamp:', error);
            return timestamp;
        }
    }

    /**
     * Escape HTML to prevent XSS
     * @param {string} text - Text to escape
     * @returns {string} Escaped text
     */
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    /**
     * Escape regex special characters
     * @param {string} text - Text to escape
     * @returns {string} Escaped text
     */
    escapeRegex(text) {
        return text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    }
}

// Export singleton instance
const memoryWidget = new MemoryWidget('memoryWidgetContainer');

// Auto-initialize when DOM is ready
if (typeof window !== 'undefined') {
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => {
            memoryWidget.initialize();
        });
    } else {
        memoryWidget.initialize();
    }
}

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = memoryWidget;
}
