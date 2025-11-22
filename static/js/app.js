/**
 * Main Dashboard Application
 * Entry point for the Live Transaction Inspector admin dashboard
 * Coordinates WebSocket, transaction list, and filter components
 */

// Import components (using global scope since modules are loaded via script tags)
// Components are available as global singletons: wsClient, transactionList, filters

class DashboardApp {
    constructor() {
        this.isInitialized = false;
        this.loadStartTime = null;
    }

    /**
     * Initialize the dashboard application
     */
    async init() {
        this.loadStartTime = performance.now();
        console.log('Initializing Live Transaction Inspector dashboard...');

        try {
            // Initialize components
            this.initializeComponents();

            // Fetch initial transaction data from API
            await this.fetchInitialData();

            // Set up WebSocket event listeners
            this.setupWebSocketListeners();

            // Wire up filter controls
            this.setupFilterControls();

            // Mark as initialized
            this.isInitialized = true;

            const loadTime = performance.now() - this.loadStartTime;
            console.log(`Dashboard initialized in ${loadTime.toFixed(2)}ms`);

            // Ensure page load is within 1 second requirement
            if (loadTime > 1000) {
                console.warn(`Page load time (${loadTime.toFixed(2)}ms) exceeded 1 second requirement`);
            }

        } catch (error) {
            console.error('Failed to initialize dashboard:', error);
            this.showErrorState('Failed to initialize dashboard. Please refresh the page.');
        }
    }

    /**
     * Initialize all dashboard components
     */
    initializeComponents() {
        console.log('Initializing components...');

        // Transaction list is already initialized via DOMContentLoaded in its module
        // WebSocket client is already initialized via DOMContentLoaded in its module
        // Filters component needs to be initialized with callback
        
        // Verify components are available
        if (typeof transactionList === 'undefined') {
            throw new Error('Transaction list component not loaded');
        }

        if (typeof filters === 'undefined') {
            throw new Error('Filters component not loaded');
        }

        if (typeof wsClient === 'undefined') {
            throw new Error('WebSocket client not loaded');
        }

        console.log('All components verified');
    }

    /**
     * Fetch initial transaction data from REST API
     */
    async fetchInitialData() {
        console.log('Fetching initial transaction data...');

        try {
            const response = await fetch('/api/transactions?limit=50');
            
            if (!response.ok) {
                throw new Error(`API request failed: ${response.status} ${response.statusText}`);
            }

            const data = await response.json();
            
            if (data.success && Array.isArray(data.transactions)) {
                console.log(`Loaded ${data.transactions.length} initial transactions`);
                
                // Set transactions in filter component
                filters.setTransactions(data.transactions);
                
                // Render initial transaction list
                transactionList.renderTransactionList(data.transactions);
            } else {
                console.warn('Unexpected API response format:', data);
            }

        } catch (error) {
            console.error('Failed to fetch initial data:', error);
            // Don't throw - allow dashboard to continue with empty state
            this.showErrorNotification('Failed to load initial transactions. Check your connection.');
        }
    }

    /**
     * Set up WebSocket event listeners for real-time updates
     */
    setupWebSocketListeners() {
        console.log('Setting up WebSocket event listeners...');

        // Connection status updates
        wsClient.on('connected', (data) => {
            console.log('WebSocket connected:', data);
            this.updateConnectionStatus(true);
            // Show success notification on reconnection (but not initial connection)
            if (data.reconnected) {
                if (typeof utils !== 'undefined' && utils.showSuccessNotification) {
                    utils.showSuccessNotification('Real-time updates reconnected');
                }
            }
        });

        wsClient.on('disconnected', (data) => {
            console.log('WebSocket disconnected:', data);
            this.updateConnectionStatus(false);
            // Show warning notification
            if (typeof utils !== 'undefined' && utils.showInfoNotification) {
                utils.showInfoNotification('Real-time updates disconnected. Attempting to reconnect...');
            }
        });
        
        // Connection status changes
        wsClient.on('connection_status', (data) => {
            if (!data.connected && data.attempts >= 5) {
                // Show error after multiple failed attempts
                if (typeof utils !== 'undefined' && utils.showErrorNotification) {
                    utils.showErrorNotification('Unable to establish real-time connection. Please refresh the page.');
                }
            }
        });

        // Transaction created - add to list
        wsClient.on('transaction_created', (data) => {
            console.log('New transaction created:', data);
            
            if (data.transaction) {
                // Add to transaction list
                transactionList.addTransaction(data.transaction);
                
                // Update filters with new transaction
                const allTransactions = transactionList.getTransactions();
                filters.setTransactions(allTransactions);
            }
        });

        // Transaction updated - update in list
        wsClient.on('transaction_updated', (data) => {
            console.log('Transaction updated:', data);
            
            if (data.transaction) {
                // Update transaction in list
                transactionList.updateTransaction(data.transaction);
                
                // Update filters
                const allTransactions = transactionList.getTransactions();
                filters.setTransactions(allTransactions);
            }
        });

        // Transaction completed - update in list
        wsClient.on('transaction_completed', (data) => {
            console.log('Transaction completed:', data);
            
            if (data.transaction) {
                // Update transaction in list
                transactionList.updateTransaction(data.transaction);
                
                // Update filters
                const allTransactions = transactionList.getTransactions();
                filters.setTransactions(allTransactions);
            }
        });

        // Transaction failed - update in list
        wsClient.on('transaction_failed', (data) => {
            console.log('Transaction failed:', data);
            
            if (data.transaction) {
                // Update transaction in list
                transactionList.updateTransaction(data.transaction);
                
                // Update filters
                const allTransactions = transactionList.getTransactions();
                filters.setTransactions(allTransactions);
            }
        });

        // Context updated - refresh Memory Widget
        wsClient.on('context_updated', (data) => {
            console.log('Context updated:', data);
            
            if (typeof memoryWidget !== 'undefined') {
                // Fetch and update current context
                memoryWidget.fetchCurrentContext();
            }
        });

        // Context flash - trigger visual indicator
        wsClient.on('context_flash', (data) => {
            console.log('Context flash:', data);
            
            if (typeof memoryWidget !== 'undefined') {
                memoryWidget.flashContext();
            }
        });

        // Context cleared - update Memory Widget
        wsClient.on('context_cleared', (data) => {
            console.log('Context cleared:', data);
            
            if (typeof memoryWidget !== 'undefined') {
                if (data.data && data.data.type === 'chat') {
                    memoryWidget.updateChatMessages([]);
                } else if (data.data && data.data.type === 'transcript') {
                    memoryWidget.updateTranscript(null);
                }
            }
        });

        // Context config updated - update Memory Widget
        wsClient.on('context_config_updated', (data) => {
            console.log('Context config updated:', data);
            
            if (typeof memoryWidget !== 'undefined' && data.data && data.data.config) {
                memoryWidget.updateConfig(data.data.config);
            }
        });

        console.log('WebSocket event listeners configured');
    }

    /**
     * Wire up filter controls to filter module
     */
    setupFilterControls() {
        console.log('Setting up filter controls...');

        // Initialize filters with callback for when filters change
        filters.init((filteredTransactions) => {
            console.log(`Filters applied, showing ${filteredTransactions.length} transactions`);
            
            // Re-render transaction list with filtered results
            transactionList.renderTransactionList(filteredTransactions);
        });

        console.log('Filter controls configured');
    }

    /**
     * Update connection status indicator in UI
     * @param {boolean} connected - Connection state
     */
    updateConnectionStatus(connected) {
        const statusIndicator = document.getElementById('statusIndicator');
        const statusText = document.getElementById('connection-status');

        if (statusIndicator && statusText) {
            if (connected) {
                statusIndicator.className = 'status-indicator status-connected';
                statusText.textContent = 'Connected';
                statusText.className = 'status-text status-connected';
            } else {
                statusIndicator.className = 'status-indicator status-disconnected';
                statusText.textContent = 'Disconnected';
                statusText.className = 'status-text status-disconnected';
            }
        }
    }

    /**
     * Show error state in the UI
     * @param {string} message - Error message to display
     */
    showErrorState(message) {
        const container = document.getElementById('transactionListContainer');
        if (container) {
            container.innerHTML = `
                <div class="error-state">
                    <p class="error-message">${this.escapeHtml(message)}</p>
                </div>
            `;
        }
    }

    /**
     * Show error notification (non-blocking)
     * @param {string} message - Error message
     */
    showErrorNotification(message) {
        console.error('Error notification:', message);
        // Use the notification system from utils
        if (typeof utils !== 'undefined' && utils.showErrorNotification) {
            utils.showErrorNotification(message);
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
     * Get initialization status
     * @returns {boolean} True if initialized
     */
    isReady() {
        return this.isInitialized;
    }

    /**
     * Get page load time
     * @returns {number} Load time in milliseconds
     */
    getLoadTime() {
        if (this.loadStartTime) {
            return performance.now() - this.loadStartTime;
        }
        return 0;
    }
}

// Create singleton instance
const dashboardApp = new DashboardApp();

// Initialize when DOM is ready
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
        dashboardApp.init();
    });
} else {
    // DOM already loaded
    dashboardApp.init();
}

// Export for testing and debugging
if (typeof window !== 'undefined') {
    window.dashboardApp = dashboardApp;
}

// Export for module systems
if (typeof module !== 'undefined' && module.exports) {
    module.exports = dashboardApp;
}
