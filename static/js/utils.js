/**
 * Utility Functions Module
 * Provides common utility functions for formatting and text manipulation
 */

/**
 * Format timestamp to readable string with consistent timezone formatting
 * @param {string|Date} timestamp - ISO timestamp string or Date object
 * @returns {string} Formatted timestamp
 */
function formatTimestamp(timestamp) {
    if (!timestamp) return 'N/A';
    
    try {
        const date = new Date(timestamp);
        
        // Check if date is valid
        if (isNaN(date.getTime())) {
            return 'Invalid Date';
        }
        
        // Use consistent timezone formatting (local time with full details)
        return date.toLocaleString('en-US', {
            year: 'numeric',
            month: 'short',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit',
            hour12: true
        });
    } catch (error) {
        console.error('Error formatting timestamp:', error);
        return String(timestamp);
    }
}

/**
 * Format duration from milliseconds to readable format
 * @param {number} ms - Duration in milliseconds
 * @returns {string} Formatted duration (e.g., "150ms", "2.50s", "1m 30s")
 */
function formatDuration(ms) {
    if (ms === null || ms === undefined || isNaN(ms)) {
        return 'N/A';
    }
    
    // Convert to number if string
    const duration = Number(ms);
    
    if (duration < 0) {
        return '0ms';
    }
    
    // Less than 1 second: show milliseconds
    if (duration < 1000) {
        return `${Math.round(duration)}ms`;
    }
    
    // Less than 1 minute: show seconds with 2 decimal places
    if (duration < 60000) {
        return `${(duration / 1000).toFixed(2)}s`;
    }
    
    // 1 minute or more: show minutes and seconds
    const minutes = Math.floor(duration / 60000);
    const seconds = Math.floor((duration % 60000) / 1000);
    return `${minutes}m ${seconds}s`;
}

/**
 * Escape HTML to prevent XSS attacks
 * @param {string} text - Text to escape
 * @returns {string} HTML-escaped text
 */
function escapeHtml(text) {
    if (text === null || text === undefined) {
        return '';
    }
    
    // Convert to string if not already
    const str = String(text);
    
    // Create a temporary div element to use browser's built-in escaping
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

/**
 * Truncate text to specified length with ellipsis
 * @param {string} text - Text to truncate
 * @param {number} maxLength - Maximum length (default: 100)
 * @param {string} ellipsis - Ellipsis string (default: '...')
 * @returns {string} Truncated text
 */
function truncateText(text, maxLength = 100, ellipsis = '...') {
    if (!text) {
        return '';
    }
    
    const str = String(text);
    
    if (str.length <= maxLength) {
        return str;
    }
    
    // Truncate and add ellipsis
    return str.substring(0, maxLength - ellipsis.length) + ellipsis;
}

/**
 * Show error notification toast
 * @param {string} message - Error message to display
 * @param {number} duration - Duration in milliseconds (default: 5000)
 */
function showErrorNotification(message, duration = 5000) {
    // Create notification container if it doesn't exist
    let container = document.getElementById('notification-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'notification-container';
        container.className = 'notification-container';
        document.body.appendChild(container);
    }
    
    // Create notification element
    const notification = document.createElement('div');
    notification.className = 'notification notification-error';
    notification.innerHTML = `
        <span class="notification-icon">⚠️</span>
        <span class="notification-message">${escapeHtml(message)}</span>
        <button class="notification-close" onclick="this.parentElement.remove()">×</button>
    `;
    
    // Add to container
    container.appendChild(notification);
    
    // Auto-remove after duration
    setTimeout(() => {
        if (notification.parentElement) {
            notification.classList.add('notification-fade-out');
            setTimeout(() => notification.remove(), 300);
        }
    }, duration);
}

/**
 * Show success notification toast
 * @param {string} message - Success message to display
 * @param {number} duration - Duration in milliseconds (default: 3000)
 */
function showSuccessNotification(message, duration = 3000) {
    // Create notification container if it doesn't exist
    let container = document.getElementById('notification-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'notification-container';
        container.className = 'notification-container';
        document.body.appendChild(container);
    }
    
    // Create notification element
    const notification = document.createElement('div');
    notification.className = 'notification notification-success';
    notification.innerHTML = `
        <span class="notification-icon">✓</span>
        <span class="notification-message">${escapeHtml(message)}</span>
        <button class="notification-close" onclick="this.parentElement.remove()">×</button>
    `;
    
    // Add to container
    container.appendChild(notification);
    
    // Auto-remove after duration
    setTimeout(() => {
        if (notification.parentElement) {
            notification.classList.add('notification-fade-out');
            setTimeout(() => notification.remove(), 300);
        }
    }, duration);
}

/**
 * Show info notification toast
 * @param {string} message - Info message to display
 * @param {number} duration - Duration in milliseconds (default: 4000)
 */
function showInfoNotification(message, duration = 4000) {
    // Create notification container if it doesn't exist
    let container = document.getElementById('notification-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'notification-container';
        container.className = 'notification-container';
        document.body.appendChild(container);
    }
    
    // Create notification element
    const notification = document.createElement('div');
    notification.className = 'notification notification-info';
    notification.innerHTML = `
        <span class="notification-icon">ℹ️</span>
        <span class="notification-message">${escapeHtml(message)}</span>
        <button class="notification-close" onclick="this.parentElement.remove()">×</button>
    `;
    
    // Add to container
    container.appendChild(notification);
    
    // Auto-remove after duration
    setTimeout(() => {
        if (notification.parentElement) {
            notification.classList.add('notification-fade-out');
            setTimeout(() => notification.remove(), 300);
        }
    }, duration);
}

// Export functions for use in other modules
if (typeof module !== 'undefined' && module.exports) {
    // CommonJS export (for Node.js/testing)
    module.exports = {
        formatTimestamp,
        formatDuration,
        escapeHtml,
        truncateText,
        showErrorNotification,
        showSuccessNotification,
        showInfoNotification
    };
}

// Also export for browser/ES6 modules
if (typeof window !== 'undefined') {
    window.utils = {
        formatTimestamp,
        formatDuration,
        escapeHtml,
        truncateText,
        showErrorNotification,
        showSuccessNotification,
        showInfoNotification
    };
}
