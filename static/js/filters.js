/**
 * Filter Component
 * Manages filtering and searching of transactions in the admin dashboard
 */

class Filters {
    constructor() {
        this.searchInput = null;
        this.sourceTypeFilter = null;
        this.dateRangeStart = null;
        this.dateRangeEnd = null;
        this.clearFiltersBtn = null;
        
        this.allTransactions = [];
        this.filteredTransactions = [];
        this.onFilterChange = null;
        
        this.debounceTimer = null;
        this.debounceDelay = 150; // ms - ensures < 200ms response time
    }

    /**
     * Initialize the filter component
     * @param {Function} onFilterChange - Callback when filters change
     */
    init(onFilterChange) {
        this.onFilterChange = onFilterChange;
        
        // Get DOM elements
        this.searchInput = document.getElementById('searchInput');
        this.sourceTypeFilter = document.getElementById('sourceTypeFilter');
        this.dateRangeStart = document.getElementById('dateRangeStart');
        this.dateRangeEnd = document.getElementById('dateRangeEnd');
        this.clearFiltersBtn = document.getElementById('clearFiltersBtn');
        
        if (!this.searchInput || !this.sourceTypeFilter || !this.dateRangeStart || 
            !this.dateRangeEnd || !this.clearFiltersBtn) {
            console.error('Filter elements not found');
            return;
        }
        
        // Set up event listeners
        this.setupEventListeners();
        
        console.log('Filter component initialized');
    }

    /**
     * Set up event listeners for filter controls
     */
    setupEventListeners() {
        // Search input with debounce
        this.searchInput.addEventListener('input', () => {
            this.debouncedApplyFilters();
        });
        
        // Source type filter
        this.sourceTypeFilter.addEventListener('change', () => {
            this.applyFilters();
        });
        
        // Date range filters
        this.dateRangeStart.addEventListener('change', () => {
            this.applyFilters();
        });
        
        this.dateRangeEnd.addEventListener('change', () => {
            this.applyFilters();
        });
        
        // Clear filters button
        this.clearFiltersBtn.addEventListener('click', () => {
            this.clearFilters();
        });
    }

    /**
     * Set the full list of transactions to filter
     * @param {Array} transactions - Array of transaction objects
     */
    setTransactions(transactions) {
        this.allTransactions = transactions;
        this.applyFilters();
    }

    /**
     * Apply all active filters to the transaction list
     */
    applyFilters() {
        const startTime = performance.now();
        
        let filtered = [...this.allTransactions];
        
        // Apply search filter
        const searchQuery = this.searchInput ? this.searchInput.value.trim() : '';
        if (searchQuery) {
            filtered = this.applySearchFilter(filtered, searchQuery);
        }
        
        // Apply source type filter
        const sourceType = this.sourceTypeFilter ? this.sourceTypeFilter.value : '';
        if (sourceType) {
            filtered = this.applySourceTypeFilter(filtered, sourceType);
        }
        
        // Apply date range filter
        const startDate = this.dateRangeStart ? this.dateRangeStart.value : '';
        const endDate = this.dateRangeEnd ? this.dateRangeEnd.value : '';
        if (startDate || endDate) {
            filtered = this.applyDateRangeFilter(filtered, startDate, endDate);
        }
        
        this.filteredTransactions = filtered;
        
        const endTime = performance.now();
        const duration = endTime - startTime;
        
        console.log(`Filters applied in ${duration.toFixed(2)}ms`);
        
        // Notify listeners
        if (this.onFilterChange) {
            this.onFilterChange(this.filteredTransactions);
        }
    }

    /**
     * Apply filters with debouncing for performance
     */
    debouncedApplyFilters() {
        clearTimeout(this.debounceTimer);
        this.debounceTimer = setTimeout(() => {
            this.applyFilters();
        }, this.debounceDelay);
    }

    /**
     * Apply text search filter across all transaction fields
     * @param {Array} transactions - Transactions to filter
     * @param {string} query - Search query
     * @returns {Array} Filtered transactions
     */
    applySearchFilter(transactions, query) {
        if (!query) return transactions;
        
        const lowerQuery = query.toLowerCase();
        
        return transactions.filter(transaction => {
            // Search across all relevant fields
            const searchableFields = [
                transaction.id,
                transaction.status,
                transaction.trigger_source,
                transaction.trigger_user,
                transaction.trigger_message,
                transaction.system_prompt,
                transaction.user_input,
                transaction.final_prompt,
                transaction.ai_response_raw,
                transaction.ai_model,
                transaction.ai_error,
                transaction.outbound_message,
                transaction.outbound_destination,
                transaction.outbound_error
            ];
            
            // Check if any field contains the search query
            return searchableFields.some(field => {
                if (field && typeof field === 'string') {
                    return field.toLowerCase().includes(lowerQuery);
                }
                return false;
            });
        });
    }

    /**
     * Apply source type filter
     * @param {Array} transactions - Transactions to filter
     * @param {string} sourceType - Source type to filter by
     * @returns {Array} Filtered transactions
     */
    applySourceTypeFilter(transactions, sourceType) {
        if (!sourceType) return transactions;
        
        return transactions.filter(transaction => {
            return transaction.trigger_source === sourceType;
        });
    }

    /**
     * Apply date range filter
     * @param {Array} transactions - Transactions to filter
     * @param {string} startDate - Start date (ISO string or datetime-local format)
     * @param {string} endDate - End date (ISO string or datetime-local format)
     * @returns {Array} Filtered transactions
     */
    applyDateRangeFilter(transactions, startDate, endDate) {
        return transactions.filter(transaction => {
            const transactionDate = new Date(transaction.created_at);
            
            // Check start date
            if (startDate) {
                const start = new Date(startDate);
                if (transactionDate < start) {
                    return false;
                }
            }
            
            // Check end date
            if (endDate) {
                const end = new Date(endDate);
                if (transactionDate > end) {
                    return false;
                }
            }
            
            return true;
        });
    }

    /**
     * Clear all filters and restore full transaction list
     */
    clearFilters() {
        // Clear input values
        if (this.searchInput) {
            this.searchInput.value = '';
        }
        
        if (this.sourceTypeFilter) {
            this.sourceTypeFilter.value = '';
        }
        
        if (this.dateRangeStart) {
            this.dateRangeStart.value = '';
        }
        
        if (this.dateRangeEnd) {
            this.dateRangeEnd.value = '';
        }
        
        // Reapply filters (which will now show all transactions)
        this.applyFilters();
    }

    /**
     * Get currently filtered transactions
     * @returns {Array} Filtered transactions
     */
    getFilteredTransactions() {
        return this.filteredTransactions;
    }

    /**
     * Get current filter state
     * @returns {Object} Current filter values
     */
    getFilterState() {
        return {
            searchQuery: this.searchInput ? this.searchInput.value : '',
            sourceType: this.sourceTypeFilter ? this.sourceTypeFilter.value : '',
            startDate: this.dateRangeStart ? this.dateRangeStart.value : '',
            endDate: this.dateRangeEnd ? this.dateRangeEnd.value : ''
        };
    }

    /**
     * Check if any filters are active
     * @returns {boolean} True if any filter is active
     */
    hasActiveFilters() {
        const state = this.getFilterState();
        return !!(state.searchQuery || state.sourceType || state.startDate || state.endDate);
    }
}

// Export singleton instance
const filters = new Filters();

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = filters;
}

// Also export for ES6 modules
if (typeof window !== 'undefined') {
    window.filters = filters;
}
