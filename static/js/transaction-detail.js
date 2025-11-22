/**
 * Transaction Detail Component
 * Handles rendering of detailed transaction information in expanded view
 */

class TransactionDetail {
    constructor() {
        this.slowTransactionThreshold = 3000; // 3 seconds in milliseconds
    }

    /**
     * Render complete transaction detail showing all five components
     * @param {Object} transaction - Transaction object
     * @returns {Object} Object containing rendered detail sections
     */
    renderTransactionDetail(transaction) {
        return {
            inboundTrigger: this.renderInboundTrigger(transaction),
            promptAssembly: this.renderPromptAssembly(transaction),
            aiResponse: this.renderAIResponse(transaction),
            outboundAction: this.renderOutboundAction(transaction),
            metadata: this.renderMetadata(transaction)
        };
    }

    /**
     * Render Inbound Trigger section
     * @param {Object} transaction - Transaction object
     * @returns {Object} Inbound trigger data
     */
    renderInboundTrigger(transaction) {
        return {
            source: transaction.trigger_source || 'N/A',
            user: transaction.trigger_user || 'N/A',
            message: transaction.trigger_message || 'N/A',
            timestamp: this.formatTimestamp(transaction.trigger_timestamp)
        };
    }

    /**
     * Render Prompt Assembly section
     * @param {Object} transaction - Transaction object
     * @returns {Object} Prompt assembly data
     */
    renderPromptAssembly(transaction) {
        return {
            systemPrompt: transaction.system_prompt || 'N/A',
            userInput: transaction.user_input || 'N/A',
            finalPrompt: transaction.final_prompt || 'N/A'
        };
    }

    /**
     * Render AI Response section
     * @param {Object} transaction - Transaction object
     * @returns {Object} AI response data
     */
    renderAIResponse(transaction) {
        return {
            model: transaction.ai_model || 'N/A',
            rawResponse: transaction.ai_response_raw || 'N/A',
            error: transaction.ai_error || null,
            hasError: !!transaction.ai_error
        };
    }

    /**
     * Render Outbound Action section
     * @param {Object} transaction - Transaction object
     * @returns {Object} Outbound action data
     */
    renderOutboundAction(transaction) {
        return {
            formattedMessage: transaction.outbound_message || 'N/A',
            destination: transaction.outbound_destination || 'N/A',
            confirmed: transaction.outbound_confirmed ? 'Yes' : 'No',
            error: transaction.outbound_error || null,
            hasError: !!transaction.outbound_error
        };
    }

    /**
     * Render Metadata section
     * @param {Object} transaction - Transaction object
     * @returns {Object} Metadata
     */
    renderMetadata(transaction) {
        const processingDuration = transaction.processing_duration_ms;
        const isSlow = processingDuration && processingDuration > this.slowTransactionThreshold;
        
        return {
            transactionId: transaction.id,
            createdAt: this.formatTimestamp(transaction.created_at),
            completedAt: transaction.outbound_sent_at ? 
                this.formatTimestamp(transaction.outbound_sent_at) : 'N/A',
            processingDuration: processingDuration ? 
                this.formatDuration(processingDuration) : 'N/A',
            processingDurationMs: processingDuration,
            status: transaction.status,
            isSlow: isSlow
        };
    }

    /**
     * Populate detail fields in a DOM element
     * @param {HTMLElement} element - Transaction element
     * @param {Object} transaction - Transaction object
     */
    populateDetailElement(element, transaction) {
        const details = this.renderTransactionDetail(transaction);
        
        // Populate Inbound Trigger
        this.setFieldValue(element, 'trigger-source', details.inboundTrigger.source);
        this.setFieldValue(element, 'trigger-user', details.inboundTrigger.user);
        this.setFieldValue(element, 'trigger-message', details.inboundTrigger.message);
        this.setFieldValue(element, 'trigger-timestamp', details.inboundTrigger.timestamp);
        
        // Populate Prompt Assembly
        this.setFieldValue(element, 'system-prompt', details.promptAssembly.systemPrompt);
        this.setFieldValue(element, 'user-input', details.promptAssembly.userInput);
        this.setFieldValue(element, 'final-prompt', details.promptAssembly.finalPrompt);
        
        // Populate AI Response
        this.setFieldValue(element, 'ai-model', details.aiResponse.model);
        this.setFieldValue(element, 'ai-response-raw', details.aiResponse.rawResponse);
        
        // Handle AI error display
        if (details.aiResponse.hasError) {
            const errorContainer = element.querySelector('[data-field="ai-error-container"]');
            if (errorContainer) {
                errorContainer.removeAttribute('hidden');
                this.setFieldValue(element, 'ai-error', details.aiResponse.error);
            }
        }
        
        // Populate Outbound Action
        this.setFieldValue(element, 'outbound-message', details.outboundAction.formattedMessage);
        this.setFieldValue(element, 'outbound-destination', details.outboundAction.destination);
        this.setFieldValue(element, 'outbound-confirmed', details.outboundAction.confirmed);
        
        // Handle outbound error display
        if (details.outboundAction.hasError) {
            const errorContainer = element.querySelector('[data-field="outbound-error-container"]');
            if (errorContainer) {
                errorContainer.removeAttribute('hidden');
                this.setFieldValue(element, 'outbound-error', details.outboundAction.error);
            }
        }
        
        // Populate Metadata
        this.setFieldValue(element, 'transaction-id', details.metadata.transactionId);
        this.setFieldValue(element, 'created-at', details.metadata.createdAt);
        this.setFieldValue(element, 'completed-at', details.metadata.completedAt);
        this.setFieldValue(element, 'processing-duration', details.metadata.processingDuration);
        this.setFieldValue(element, 'status', details.metadata.status);
        
        // Apply slow transaction highlighting
        if (details.metadata.isSlow) {
            const durationField = element.querySelector('[data-field="processing-duration"]');
            if (durationField) {
                durationField.classList.add('slow-transaction');
            }
        }
    }

    /**
     * Set field value with HTML escaping
     * @param {HTMLElement} element - Parent element
     * @param {string} fieldName - Field data attribute name
     * @param {string} value - Value to set
     */
    setFieldValue(element, fieldName, value) {
        const field = element.querySelector(`[data-field="${fieldName}"]`);
        if (field) {
            field.textContent = this.escapeHtml(String(value));
        }
    }

    /**
     * Check if transaction detail has all required components
     * @param {Object} details - Rendered detail object
     * @returns {boolean} True if all components are present
     */
    hasAllComponents(details) {
        return !!(
            details.inboundTrigger &&
            details.promptAssembly &&
            details.aiResponse &&
            details.outboundAction &&
            details.metadata
        );
    }

    /**
     * Validate trigger information completeness
     * @param {Object} triggerData - Inbound trigger data
     * @returns {boolean} True if all required fields are present
     */
    validateTriggerCompleteness(triggerData) {
        return !!(
            triggerData.source &&
            triggerData.message &&
            triggerData.timestamp
        );
    }

    /**
     * Validate prompt assembly completeness
     * @param {Object} promptData - Prompt assembly data
     * @returns {boolean} True if all three components are present
     */
    validatePromptCompleteness(promptData) {
        return !!(
            promptData.systemPrompt &&
            promptData.userInput &&
            promptData.finalPrompt
        );
    }

    /**
     * Validate timestamp presence
     * @param {Object} metadata - Metadata object
     * @returns {boolean} True if both timestamps are present
     */
    validateTimestampPresence(metadata) {
        return !!(
            metadata.createdAt &&
            metadata.completedAt
        );
    }

    /**
     * Calculate processing duration from timestamps
     * @param {string} createdAt - Creation timestamp
     * @param {string} completedAt - Completion timestamp
     * @returns {number} Duration in milliseconds
     */
    calculateProcessingDuration(createdAt, completedAt) {
        if (!createdAt || !completedAt) {
            return null;
        }
        
        try {
            const start = new Date(createdAt);
            const end = new Date(completedAt);
            return end - start;
        } catch (error) {
            console.error('Error calculating duration:', error);
            return null;
        }
    }

    /**
     * Check if transaction should be highlighted as slow
     * @param {number} durationMs - Processing duration in milliseconds
     * @returns {boolean} True if duration exceeds threshold
     */
    isSlowTransaction(durationMs) {
        return durationMs && durationMs > this.slowTransactionThreshold;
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
const transactionDetail = new TransactionDetail();

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = transactionDetail;
}

// Also export for ES6 modules
if (typeof window !== 'undefined') {
    window.transactionDetail = transactionDetail;
}
