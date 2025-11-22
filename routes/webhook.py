"""
Webhook endpoint for receiving triggers from Streamer.bot.
Handles incoming chat commands and initiates transaction processing.
"""
import logging
import threading
from flask import Blueprint, request, jsonify
from typing import Dict, Any
from services.transaction_service import TransactionService

logger = logging.getLogger(__name__)


webhook_bp = Blueprint('webhook', __name__, url_prefix='/webhook')

# Initialize transaction service (will be injected in app.py)
transaction_service = None


def init_webhook(service: TransactionService):
    """
    Initialize webhook blueprint with transaction service.
    
    Args:
        service: TransactionService instance to use for processing
    """
    global transaction_service
    transaction_service = service


@webhook_bp.route('/streamerbot', methods=['POST'])
def handle_streamerbot_webhook():
    """
    Receive webhook from Streamer.bot and initiate transaction pipeline.
    
    Expected request format:
    {
        "event": "chat_command",
        "user": "username",
        "message": "!askbot what is python?",
        "timestamp": "2025-11-20T10:30:00Z",
        "platform": "twitch"
    }
    
    Returns:
        JSON response with transaction ID and success status
    """
    # Validate request has JSON content
    if not request.is_json:
        return jsonify({
            'success': False,
            'error': {
                'code': 'INVALID_CONTENT_TYPE',
                'message': 'Request must have Content-Type: application/json'
            }
        }), 400
    
    data = request.get_json()
    
    # Validate required fields
    if not data:
        return jsonify({
            'success': False,
            'error': {
                'code': 'EMPTY_REQUEST',
                'message': 'Request body cannot be empty'
            }
        }), 400
    
    if 'message' not in data:
        return jsonify({
            'success': False,
            'error': {
                'code': 'MISSING_FIELD',
                'message': 'Required field "message" is missing'
            }
        }), 400
    
    # Extract trigger data
    trigger_data = {
        'source': data.get('platform', 'twitch_chat'),
        'user': data.get('user'),
        'message': data['message'],
        'timestamp': data.get('timestamp'),
        'metadata': {
            'event': data.get('event', 'chat_command'),
            'platform': data.get('platform', 'twitch')
        }
    }
    
    try:
        # Create transaction
        transaction = transaction_service.create_transaction(trigger_data)
        
        # Process transaction asynchronously
        thread = threading.Thread(
            target=transaction_service.process_transaction,
            args=(transaction.id,)
        )
        thread.daemon = True
        thread.start()
        
        # Return transaction ID immediately
        return jsonify({
            'success': True,
            'transaction_id': transaction.id,
            'message': 'Processing request'
        }), 202  # 202 Accepted for async processing
        
    except ValueError as e:
        # Validation error
        logger.warning(f"Webhook validation error: {e}")
        return jsonify({
            'success': False,
            'error': {
                'code': 'VALIDATION_ERROR',
                'message': str(e)
            }
        }), 400
    except Exception as e:
        # Log error and return error response
        logger.error(f"Webhook processing failed: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': {
                'code': 'INTERNAL_ERROR',
                'message': f'Failed to process webhook: {str(e)}'
            }
        }), 500
