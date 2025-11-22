/**
 * WebSocket Client Module
 * Manages WebSocket connection to Flask-SocketIO backend with automatic reconnection
 */

class WebSocketClient {
    constructor() {
        this.socket = null;
        this.isConnected = false;
        this.reconnectAttempts = 0;
        this.maxReconnectAttempts = 10;
        this.baseReconnectDelay = 1000; // 1 second
        this.reconnectTimer = null;
        this.eventHandlers = {
            'connected': [],
            'disconnected': [],
            'transaction_created': [],
            'transaction_updated': [],
            'transaction_completed': [],
            'transaction_failed': [],
            'connection_status': [],
            'context_updated': [],
            'context_flash': [],
            'context_cleared': [],
            'context_config_updated': []
        };
    }

    /**
     * Initialize WebSocket connection
     */
    connect() {
        try {
            // Connect to Flask-SocketIO server
            this.socket = io({
                transports: ['websocket', 'polling'],
                reconnection: false // We'll handle reconnection manually
            });

            this.setupEventListeners();
            
        } catch (error) {
            console.error('Failed to initialize WebSocket connection:', error);
            this.scheduleReconnect();
        }
    }

    /**
     * Set up event listeners for WebSocket events
     */
    setupEventListeners() {
        // Connection established
        this.socket.on('connect', () => {
            console.log('WebSocket connected');
            this.isConnected = true;
            this.reconnectAttempts = 0;
            this.updateConnectionStatus(true);
            
            // Subscribe to transaction updates
            this.socket.emit('subscribe_transactions');
            
            // Subscribe to context updates
            this.socket.emit('join', 'context');
            
            this.emit('connected', { timestamp: new Date().toISOString() });
        });

        // Connection lost
        this.socket.on('disconnect', (reason) => {
            console.log('WebSocket disconnected:', reason);
            this.isConnected = false;
            this.updateConnectionStatus(false);
            this.emit('disconnected', { reason, timestamp: new Date().toISOString() });
            
            // Schedule reconnection if not a manual disconnect
            if (reason !== 'io client disconnect') {
                this.scheduleReconnect();
            }
        });

        // Connection error
        this.socket.on('connect_error', (error) => {
            console.error('WebSocket connection error:', error);
            this.isConnected = false;
            this.updateConnectionStatus(false);
            this.scheduleReconnect();
        });

        // Transaction events
        this.socket.on('transaction_created', (data) => {
            console.log('Transaction created:', data.transaction_id);
            this.emit('transaction_created', data);
        });

        this.socket.on('transaction_updated', (data) => {
            console.log('Transaction updated:', data.transaction_id);
            this.emit('transaction_updated', data);
        });

        this.socket.on('transaction_completed', (data) => {
            console.log('Transaction completed:', data.transaction_id);
            this.emit('transaction_completed', data);
        });

        this.socket.on('transaction_failed', (data) => {
            console.log('Transaction failed:', data.transaction_id);
            this.emit('transaction_failed', data);
        });

        // System status events
        this.socket.on('connection_status', (data) => {
            console.log('Connection status update:', data);
            this.emit('connection_status', data);
        });

        // Context events
        this.socket.on('context_updated', (data) => {
            console.log('Context updated:', data);
            this.emit('context_updated', data);
        });

        this.socket.on('context_flash', (data) => {
            console.log('Context flash:', data);
            this.emit('context_flash', data);
        });

        this.socket.on('context_cleared', (data) => {
            console.log('Context cleared:', data);
            this.emit('context_cleared', data);
        });

        this.socket.on('context_config_updated', (data) => {
            console.log('Context config updated:', data);
            this.emit('context_config_updated', data);
        });
    }

    /**
     * Schedule reconnection with exponential backoff
     */
    scheduleReconnect() {
        // Clear any existing reconnect timer
        if (this.reconnectTimer) {
            clearTimeout(this.reconnectTimer);
        }

        // Check if we've exceeded max attempts
        if (this.reconnectAttempts >= this.maxReconnectAttempts) {
            console.error('Max reconnection attempts reached');
            this.updateConnectionStatus(false, 'Max reconnection attempts reached');
            return;
        }

        // Calculate delay with exponential backoff
        const delay = Math.min(
            this.baseReconnectDelay * Math.pow(2, this.reconnectAttempts),
            30000 // Max 30 seconds
        );

        console.log(`Scheduling reconnection attempt ${this.reconnectAttempts + 1} in ${delay}ms`);
        
        this.reconnectAttempts++;
        
        this.reconnectTimer = setTimeout(() => {
            console.log('Attempting to reconnect...');
            this.connect();
        }, delay);
    }

    /**
     * Manually disconnect
     */
    disconnect() {
        if (this.reconnectTimer) {
            clearTimeout(this.reconnectTimer);
            this.reconnectTimer = null;
        }
        
        if (this.socket) {
            this.socket.disconnect();
        }
        
        this.isConnected = false;
        this.updateConnectionStatus(false);
    }

    /**
     * Register event handler
     * @param {string} event - Event name
     * @param {function} handler - Event handler function
     */
    on(event, handler) {
        if (this.eventHandlers[event]) {
            this.eventHandlers[event].push(handler);
        } else {
            console.warn(`Unknown event type: ${event}`);
        }
    }

    /**
     * Unregister event handler
     * @param {string} event - Event name
     * @param {function} handler - Event handler function to remove
     */
    off(event, handler) {
        if (this.eventHandlers[event]) {
            const index = this.eventHandlers[event].indexOf(handler);
            if (index > -1) {
                this.eventHandlers[event].splice(index, 1);
            }
        }
    }

    /**
     * Emit event to registered handlers
     * @param {string} event - Event name
     * @param {object} data - Event data
     */
    emit(event, data) {
        if (this.eventHandlers[event]) {
            this.eventHandlers[event].forEach(handler => {
                try {
                    handler(data);
                } catch (error) {
                    console.error(`Error in event handler for ${event}:`, error);
                }
            });
        }
    }

    /**
     * Update connection status in UI
     * @param {boolean} connected - Connection state
     * @param {string} message - Optional status message
     */
    updateConnectionStatus(connected, message = '') {
        const statusElement = document.getElementById('connection-status');
        if (statusElement) {
            if (connected) {
                statusElement.textContent = 'Connected';
                statusElement.className = 'status-connected';
                statusElement.title = 'Real-time updates active';
            } else {
                statusElement.textContent = message || 'Disconnected';
                statusElement.className = 'status-disconnected';
                statusElement.title = 'Real-time updates unavailable';
                
                if (this.reconnectAttempts > 0 && this.reconnectAttempts < this.maxReconnectAttempts) {
                    statusElement.textContent = `Reconnecting... (${this.reconnectAttempts}/${this.maxReconnectAttempts})`;
                    statusElement.className = 'status-reconnecting';
                    statusElement.title = 'Attempting to reconnect to server';
                }
            }
        }
        
        // Emit connection status change for other components
        this.emit('connection_status', { connected, message, attempts: this.reconnectAttempts });
    }

    /**
     * Get current connection state
     * @returns {boolean} Connection state
     */
    getConnectionState() {
        return this.isConnected;
    }

    /**
     * Send message to server (if needed for future features)
     * @param {string} event - Event name
     * @param {object} data - Data to send
     */
    send(event, data) {
        if (this.socket && this.isConnected) {
            this.socket.emit(event, data);
        } else {
            console.warn('Cannot send message: WebSocket not connected');
        }
    }
}

// Export singleton instance
const wsClient = new WebSocketClient();

// Auto-connect when module loads (can be disabled if needed)
if (typeof window !== 'undefined') {
    window.addEventListener('DOMContentLoaded', () => {
        wsClient.connect();
    });
}

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = wsClient;
}
