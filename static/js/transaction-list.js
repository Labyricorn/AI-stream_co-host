/**
 * Transaction List Component
 * Manages the display and interaction of transaction list in the admin dashboard
 */

class TransactionList {
    constructor() {
        this.transactions = [];
        this.maxTransactions = 50;
        this.container = null;
        this.emptyState = null;
        this.countElement = null;
        this.expandedTransactions = new Set();
    }

    /**
     * Initialize the transaction list component
     */
    init() {
        this.container = document.getElementById('transactionListContainer');
        this.emptyState = document.getElementById('emptyState');
        this.countElement = document.getElementById('transactionCount');
        
        if (!this.container) {
            console.error('Transaction list container not found');
            return;
        }
        
        console.log('Transaction list component initialized');
    }

    /**
     * Render the complete transaction list
     * @param {Array} transactions - Array of transaction objects
     */
    renderTransactionList(transactions) {
        if (!this.container) {
            console.error('Container not initialized');
            return;
        }

        // Sort transactions chronologically (newest first)
        const sortedTransactions = this.sortTransactionsChronologically(transactions);
        
        // Limit to most recent 50 transactions
        this.transactions = sortedTransactions.slice(0, this.maxTransactions);
        
        // Clear existing content
        this.container.innerHTML = '';
        
        // Show empty state if no transactions
        if (this.transactions.length === 0) {
            this.showEmptyState();
            this.updateCount(0);
            return;
        }
        
        // Hide empty state
        this.hideEmptyState();
        
        // Render each transaction
        this.transactions.forEach(transaction => {
            const element = this.createTransactionElement(transaction);
            this.container.appendChild(element);
        });
        
        // Update count
        this.updateCount(this.transactions.length);
    }

    /**
     * Add a new transaction to the list (prepend to top)
     * @param {Object} transaction - Transaction object
     */
    addTransaction(transaction) {
        if (!this.container) {
            console.error('Container not initialized');
            return;
        }

        // Hide empty state if visible
        this.hideEmptyState();
        
        // Add to beginning of array
        this.transactions.unshift(transaction);
        
        // Limit to max transactions
        if (this.transactions.length > this.maxTransactions) {
            this.transactions = this.transactions.slice(0, this.maxTransactions);
            
            // Remove last element from DOM
            const lastElement = this.container.lastElementChild;
            if (lastElement && lastElement.classList.contains('transaction-item')) {
                lastElement.remove();
            }
        }
        
        // Create and prepend new element
        const element = this.createTransactionElement(transaction);
        this.container.insertBefore(element, this.container.firstChild);
        
        // Update count
        this.updateCount(this.transactions.length);
    }

    /**
     * Update an existing transaction in the list
     * @param {Object} transaction - Updated transaction object
     */
    updateTransaction(transaction) {
        if (!this.container) {
            console.error('Container not initialized');
            return;
        }

        // Find transaction in array
        const index = this.transactions.findIndex(t => t.id === transaction.id);
        
        if (index === -1) {
            // Transaction not found, add it
            this.addTransaction(transaction);
            return;
        }
        
        // Update transaction in array
        this.transactions[index] = transaction;
        
        // Find element in DOM
        const element = this.container.querySelector(`[data-transaction-id="${transaction.id}"]`);
        
        if (element) {
            // Check if it was expanded
            const wasExpanded = this.expandedTransactions.has(transaction.id);
            
            // Create new element
            const newElement = this.createTransactionElement(transaction);
            
            // Restore expanded state if it was expanded
            if (wasExpanded) {
                this.expandTransaction(newElement, transaction.id);
            }
            
            // Replace old element with new one
            element.replaceWith(newElement);
        }
    }

    /**
     * Create a transaction element from template
     * @param {Object} transaction - Transaction object
     * @returns {HTMLElement} Transaction element
     */
    createTransactionElement(transaction) {
        const template = document.getElementById('transactionItemTemplate');
        if (!template) {
            console.error('Transaction item template not found');
            return document.createElement('div');
        }
        
        const clone = template.content.cloneNode(true);
        const article = clone.querySelector('.transaction-item');
        
        // Set transaction ID
        article.setAttribute('data-transaction-id', transaction.id);
        
        // Populate summary view
        this.populateSummary(article, transaction);
        
        // Populate detail view
        this.populateDetails(article, transaction);
        
        // Set up expand/collapse functionality
        this.setupExpandCollapse(article, transaction.id);
        
        return article;
    }

    /**
     * Populate transaction summary (collapsed view)
     * @param {HTMLElement} element - Transaction element
     * @param {Object} transaction - Transaction object
     */
    populateSummary(element, transaction) {
        // Transaction ID
        const idElement = element.querySelector('.transaction-id');
        if (idElement) {
            idElement.textContent = transaction.id.substring(0, 8);
        }
        
        // Status
        const statusElement = element.querySelector('.transaction-status');
        if (statusElement) {
            statusElement.textContent = transaction.status;
            statusElement.className = `transaction-status status-${transaction.status}`;
        }
        
        // Timestamp
        const timestampElement = element.querySelector('.transaction-timestamp');
        if (timestampElement) {
            timestampElement.textContent = this.formatTimestamp(transaction.created_at);
        }
        
        // Source
        const sourceElement = element.querySelector('.transaction-source');
        if (sourceElement) {
            sourceElement.textContent = transaction.trigger_source || 'N/A';
        }
        
        // User
        const userElement = element.querySelector('.transaction-user');
        if (userElement) {
            userElement.textContent = transaction.trigger_user || 'N/A';
        }
        
        // Message
        const messageElement = element.querySelector('.transaction-message');
        if (messageElement) {
            const message = transaction.trigger_message || 'N/A';
            messageElement.textContent = this.truncateText(message, 50);
            messageElement.title = message; // Full text on hover
        }
        
        // Duration
        const durationElement = element.querySelector('.transaction-duration');
        if (durationElement) {
            if (transaction.processing_duration_ms) {
                const duration = this.formatDuration(transaction.processing_duration_ms);
                durationElement.textContent = duration;
                
                // Add slow warning if > 3 seconds
                if (transaction.processing_duration_ms > 3000) {
                    durationElement.classList.add('slow');
                }
            } else {
                durationElement.textContent = 'In progress...';
            }
        }
    }

    /**
     * Populate transaction details (expanded view)
     * @param {HTMLElement} element - Transaction element
     * @param {Object} transaction - Transaction object
     */
    populateDetails(element, transaction) {
        // Inbound Trigger
        this.setDetailValue(element, 'trigger-source', transaction.trigger_source);
        this.setDetailValue(element, 'trigger-user', transaction.trigger_user || 'N/A');
        this.setDetailValue(element, 'trigger-message', transaction.trigger_message);
        this.setDetailValue(element, 'trigger-timestamp', this.formatTimestamp(transaction.trigger_timestamp));
        
        // Prompt Assembly
        this.setDetailValue(element, 'system-prompt', transaction.system_prompt || 'N/A');
        this.setDetailValue(element, 'user-input', transaction.user_input || 'N/A');
        this.setDetailValue(element, 'final-prompt', transaction.final_prompt || 'N/A');
        
        // AI Response
        this.setDetailValue(element, 'ai-model', transaction.ai_model || 'N/A');
        this.setDetailValue(element, 'ai-response-raw', transaction.ai_response_raw || 'N/A');
        
        // AI Error (if present)
        if (transaction.ai_error) {
            const errorContainer = element.querySelector('[data-field="ai-error-container"]');
            if (errorContainer) {
                errorContainer.removeAttribute('hidden');
                this.setDetailValue(element, 'ai-error', transaction.ai_error);
            }
        }
        
        // Outbound Action
        this.setDetailValue(element, 'outbound-message', transaction.outbound_message || 'N/A');
        this.setDetailValue(element, 'outbound-destination', transaction.outbound_destination || 'N/A');
        this.setDetailValue(element, 'outbound-confirmed', transaction.outbound_confirmed ? 'Yes' : 'No');
        
        // Outbound Error (if present)
        if (transaction.outbound_error) {
            const errorContainer = element.querySelector('[data-field="outbound-error-container"]');
            if (errorContainer) {
                errorContainer.removeAttribute('hidden');
                this.setDetailValue(element, 'outbound-error', transaction.outbound_error);
            }
        }
        
        // Metadata
        this.setDetailValue(element, 'transaction-id', transaction.id);
        this.setDetailValue(element, 'created-at', this.formatTimestamp(transaction.created_at));
        this.setDetailValue(element, 'completed-at', transaction.outbound_sent_at ? this.formatTimestamp(transaction.outbound_sent_at) : 'N/A');
        this.setDetailValue(element, 'processing-duration', transaction.processing_duration_ms ? this.formatDuration(transaction.processing_duration_ms) : 'N/A');
        this.setDetailValue(element, 'status', transaction.status);
    }

    /**
     * Set detail field value with HTML escaping
     * @param {HTMLElement} element - Transaction element
     * @param {string} field - Field name
     * @param {string} value - Field value
     */
    setDetailValue(element, field, value) {
        const fieldElement = element.querySelector(`[data-field="${field}"]`);
        if (fieldElement) {
            fieldElement.textContent = this.escapeHtml(String(value));
        }
    }

    /**
     * Set up expand/collapse functionality for a transaction
     * @param {HTMLElement} element - Transaction element
     * @param {string} transactionId - Transaction ID
     */
    setupExpandCollapse(element, transactionId) {
        const summary = element.querySelector('.transaction-summary');
        const details = element.querySelector('.transaction-details');
        const toggle = element.querySelector('.expand-toggle');
        
        if (!summary || !details || !toggle) {
            return;
        }
        
        const handleToggle = (e) => {
            e.stopPropagation();
            
            if (this.expandedTransactions.has(transactionId)) {
                this.collapseTransaction(element, transactionId);
            } else {
                this.expandTransaction(element, transactionId);
            }
        };
        
        summary.addEventListener('click', handleToggle);
        toggle.addEventListener('click', handleToggle);
    }

    /**
     * Expand a transaction to show details
     * @param {HTMLElement} element - Transaction element
     * @param {string} transactionId - Transaction ID
     */
    expandTransaction(element, transactionId) {
        const details = element.querySelector('.transaction-details');
        if (details) {
            details.removeAttribute('hidden');
            element.classList.add('expanded');
            this.expandedTransactions.add(transactionId);
        }
    }

    /**
     * Collapse a transaction to hide details
     * @param {HTMLElement} element - Transaction element
     * @param {string} transactionId - Transaction ID
     */
    collapseTransaction(element, transactionId) {
        const details = element.querySelector('.transaction-details');
        if (details) {
            details.setAttribute('hidden', '');
            element.classList.remove('expanded');
            this.expandedTransactions.delete(transactionId);
        }
    }

    /**
     * Sort transactions chronologically (newest first)
     * @param {Array} transactions - Array of transaction objects
     * @returns {Array} Sorted transactions
     */
    sortTransactionsChronologically(transactions) {
        return [...transactions].sort((a, b) => {
            const dateA = new Date(a.created_at);
            const dateB = new Date(b.created_at);
            return dateB - dateA; // Descending order (newest first)
        });
    }

    /**
     * Show empty state message
     */
    showEmptyState() {
        if (this.emptyState) {
            this.emptyState.style.display = 'block';
        }
    }

    /**
     * Hide empty state message
     */
    hideEmptyState() {
        if (this.emptyState) {
            this.emptyState.style.display = 'none';
        }
    }

    /**
     * Update transaction count display
     * @param {number} count - Number of transactions
     */
    updateCount(count) {
        if (this.countElement) {
            const text = count === 1 ? '1 transaction' : `${count} transactions`;
            this.countElement.textContent = text;
        }
    }

    /**
     * Get all transactions
     * @returns {Array} Array of transactions
     */
    getTransactions() {
        return this.transactions;
    }

    /**
     * Clear all transactions
     */
    clear() {
        this.transactions = [];
        this.expandedTransactions.clear();
        if (this.container) {
            this.container.innerHTML = '';
        }
        this.showEmptyState();
        this.updateCount(0);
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
        if (!timestamp) return 'N/A';
        
        try {
            const date = new Date(timestamp);
            return date.toLocaleString('en-US', {
                year: 'numeric',
                month: 'short',
                day: 'numeric',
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
     * Format duration from milliseconds to readable string
     * @param {number} ms - Duration in milliseconds
     * @returns {string} Formatted duration
     */
    formatDuration(ms) {
        if (ms < 1000) {
            return `${ms}ms`;
        } else if (ms < 60000) {
            return `${(ms / 1000).toFixed(2)}s`;
        } else {
            const minutes = Math.floor(ms / 60000);
            const seconds = ((ms % 60000) / 1000).toFixed(0);
            return `${minutes}m ${seconds}s`;
        }
    }

    /**
     * Truncate text to specified length
     * @param {string} text - Text to truncate
     * @param {number} maxLength - Maximum length
     * @returns {string} Truncated text
     */
    truncateText(text, maxLength) {
        if (!text || text.length <= maxLength) {
            return text;
        }
        return text.substring(0, maxLength) + '...';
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
}

// Export singleton instance
const transactionList = new TransactionList();

// Auto-initialize when DOM is ready
if (typeof window !== 'undefined') {
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => {
            transactionList.init();
        });
    } else {
        transactionList.init();
    }
}

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = transactionList;
}
