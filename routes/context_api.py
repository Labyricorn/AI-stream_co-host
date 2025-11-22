"""
Context API endpoints for AI Short-Term Memory Widget.
Provides endpoints for context management, configuration, and export.
"""
import logging
import json
import uuid
from datetime import datetime
from flask import Blueprint, request, jsonify, Response
from typing import Optional

from services.context_service import ContextService
from models.context import ChatMessage, TranscriptSegment, ContextConfig

logger = logging.getLogger(__name__)


context_api_bp = Blueprint('context_api', __name__, url_prefix='/api/context')

# Services will be injected in app.py
context_service = None
stt_client = None


def init_context_api(service: ContextService, stt_client_instance=None):
    """
    Initialize Context API blueprint with required services.
    
    Args:
        service: ContextService instance for context operations
        stt_client_instance: Optional STTClient instance for status monitoring
    """
    global context_service, stt_client
    context_service = service
    stt_client = stt_client_instance
    logger.info("Context API initialized")


@context_api_bp.route('/current', methods=['GET'])
def get_current_context():
    """
    Get current context data (chat messages and transcript).
    
    Returns:
        JSON response with current context state
    """
    try:
        # Get current context
        context = context_service.get_current_context()
        
        # Get current configuration
        config = context_service.get_config()
        
        return jsonify({
            'success': True,
            'context': {
                'chat_messages': [msg.to_dict() for msg in context.chat_messages],
                'transcript': {
                    'text': context.transcript_text,
                    'segments': [seg.to_dict() for seg in context.transcript_segments],
                    'total_chars': context.total_transcript_chars
                },
                'config': config.to_dict()
            },
            'retrieved_at': context.retrieved_at.isoformat()
        }), 200
        
    except Exception as e:
        logger.error(f"Failed to get current context: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': {
                'code': 'INTERNAL_ERROR',
                'message': f'Failed to retrieve current context: {str(e)}'
            }
        }), 500


@context_api_bp.route('/snapshot/<snapshot_id>', methods=['GET'])
def get_snapshot(snapshot_id: str):
    """
    Get specific context snapshot by ID.
    
    Args:
        snapshot_id: Snapshot ID from URL path
    
    Returns:
        JSON response with snapshot data or 404 if not found
    """
    try:
        snapshot = context_service.get_snapshot(snapshot_id)
        
        if not snapshot:
            return jsonify({
                'success': False,
                'error': {
                    'code': 'NOT_FOUND',
                    'message': f'Snapshot {snapshot_id} not found'
                }
            }), 404
        
        return jsonify({
            'success': True,
            'snapshot': snapshot.to_dict()
        }), 200
        
    except Exception as e:
        logger.error(f"Failed to get snapshot: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': {
                'code': 'INTERNAL_ERROR',
                'message': f'Failed to retrieve snapshot: {str(e)}'
            }
        }), 500


@context_api_bp.route('/chat', methods=['POST'])
def add_chat_message():
    """
    Add chat message to context (for manual injection or testing).
    
    Request body:
        {
            "username": "viewer123",
            "message": "What is Python?",
            "platform": "twitch",
            "timestamp": "2025-11-20T10:30:00Z" (optional),
            "metadata": {} (optional)
        }
    
    Returns:
        JSON response with success status
    """
    try:
        data = request.get_json(force=True, silent=True)
        
        # Validate required fields
        if not data:
            return jsonify({
                'success': False,
                'error': {
                    'code': 'INVALID_REQUEST',
                    'message': 'Request body is required'
                }
            }), 400
        
        if not data.get('username'):
            return jsonify({
                'success': False,
                'error': {
                    'code': 'INVALID_REQUEST',
                    'message': 'username is required'
                }
            }), 400
        
        if not data.get('message'):
            return jsonify({
                'success': False,
                'error': {
                    'code': 'INVALID_REQUEST',
                    'message': 'message is required'
                }
            }), 400
        
        if not data.get('platform'):
            return jsonify({
                'success': False,
                'error': {
                    'code': 'INVALID_REQUEST',
                    'message': 'platform is required'
                }
            }), 400
        
        # Parse timestamp if provided, otherwise use current time
        timestamp = datetime.now()
        if data.get('timestamp'):
            try:
                timestamp = datetime.fromisoformat(data['timestamp'].replace('Z', '+00:00'))
            except ValueError as e:
                return jsonify({
                    'success': False,
                    'error': {
                        'code': 'INVALID_REQUEST',
                        'message': f'Invalid timestamp format: {str(e)}'
                    }
                }), 400
        
        # Create chat message
        message = ChatMessage(
            id=str(uuid.uuid4()),
            username=data['username'],
            message=data['message'],
            timestamp=timestamp,
            platform=data['platform'],
            metadata=data.get('metadata', {}),
            created_at=datetime.now()
        )
        
        # Add to context
        context_service.add_chat_message(message)
        
        logger.info(f"Added chat message from {message.username}")
        
        return jsonify({
            'success': True,
            'message_id': message.id,
            'message': 'Chat message added successfully'
        }), 201
        
    except Exception as e:
        logger.error(f"Failed to add chat message: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': {
                'code': 'INTERNAL_ERROR',
                'message': f'Failed to add chat message: {str(e)}'
            }
        }), 500


@context_api_bp.route('/transcript', methods=['POST'])
def add_transcript_segment():
    """
    Add transcript segment to context (STT webhook endpoint).
    
    Request body:
        {
            "text": "So today we're going to build a web scraper",
            "timestamp": "2025-11-20T10:29:45Z" (optional),
            "confidence": 0.95 (optional),
            "speaker": "streamer" (optional),
            "is_final": true (optional)
        }
    
    Returns:
        JSON response with success status
    """
    try:
        data = request.get_json(force=True, silent=True)
        
        # Validate required fields
        if not data:
            return jsonify({
                'success': False,
                'error': {
                    'code': 'INVALID_REQUEST',
                    'message': 'Request body is required'
                }
            }), 400
        
        if not data.get('text'):
            return jsonify({
                'success': False,
                'error': {
                    'code': 'INVALID_REQUEST',
                    'message': 'text is required'
                }
            }), 400
        
        # Parse timestamp if provided, otherwise use current time
        timestamp = datetime.now()
        if data.get('timestamp'):
            try:
                timestamp = datetime.fromisoformat(data['timestamp'].replace('Z', '+00:00'))
            except ValueError as e:
                return jsonify({
                    'success': False,
                    'error': {
                        'code': 'INVALID_REQUEST',
                        'message': f'Invalid timestamp format: {str(e)}'
                    }
                }), 400
        
        # Create transcript segment
        segment = TranscriptSegment(
            id=str(uuid.uuid4()),
            text=data['text'],
            timestamp=timestamp,
            confidence=data.get('confidence', 0.0),
            speaker=data.get('speaker'),
            created_at=datetime.now()
        )
        
        # Add to context
        context_service.add_transcript_segment(segment)
        
        logger.info(f"Added transcript segment: {segment.text[:50]}...")
        
        return jsonify({
            'success': True,
            'segment_id': segment.id,
            'message': 'Transcript segment added successfully'
        }), 201
        
    except Exception as e:
        logger.error(f"Failed to add transcript segment: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': {
                'code': 'INTERNAL_ERROR',
                'message': f'Failed to add transcript segment: {str(e)}'
            }
        }), 500


@context_api_bp.route('/chat', methods=['DELETE'])
def clear_chat_context():
    """
    Clear all messages from chat context.
    
    Returns:
        JSON response with success status
    """
    try:
        context_service.clear_chat_context()
        
        logger.info("Chat context cleared via API")
        
        return jsonify({
            'success': True,
            'message': 'Chat context cleared successfully'
        }), 200
        
    except Exception as e:
        logger.error(f"Failed to clear chat context: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': {
                'code': 'INTERNAL_ERROR',
                'message': f'Failed to clear chat context: {str(e)}'
            }
        }), 500


@context_api_bp.route('/transcript', methods=['DELETE'])
def clear_transcript_context():
    """
    Clear all text from transcript context.
    
    Returns:
        JSON response with success status
    """
    try:
        context_service.clear_transcript_context()
        
        logger.info("Transcript context cleared via API")
        
        return jsonify({
            'success': True,
            'message': 'Transcript context cleared successfully'
        }), 200
        
    except Exception as e:
        logger.error(f"Failed to clear transcript context: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': {
                'code': 'INTERNAL_ERROR',
                'message': f'Failed to clear transcript context: {str(e)}'
            }
        }), 500


@context_api_bp.route('/refresh', methods=['POST'])
def refresh_context():
    """
    Refresh context from backend (re-fetch current state).
    
    Returns:
        JSON response with refreshed context data
    """
    try:
        # Get current context (this fetches fresh data from database)
        context = context_service.get_current_context()
        
        # Get current configuration
        config = context_service.get_config()
        
        logger.info("Context refreshed via API")
        
        return jsonify({
            'success': True,
            'chat_messages': [msg.to_dict() for msg in context.chat_messages],
            'transcript': {
                'text': context.transcript_text,
                'segments': [seg.to_dict() for seg in context.transcript_segments],
                'total_chars': context.total_transcript_chars
            },
            'config': config.to_dict(),
            'retrieved_at': context.retrieved_at.isoformat(),
            'message': 'Context refreshed successfully'
        }), 200
        
    except Exception as e:
        logger.error(f"Failed to refresh context: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': {
                'code': 'INTERNAL_ERROR',
                'message': f'Failed to refresh context: {str(e)}'
            }
        }), 500


@context_api_bp.route('/config', methods=['GET'])
def get_config():
    """
    Get current context configuration.
    
    Returns:
        JSON response with configuration settings
    """
    try:
        config = context_service.get_config()
        
        return jsonify({
            'success': True,
            'config': config.to_dict()
        }), 200
        
    except Exception as e:
        logger.error(f"Failed to get configuration: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': {
                'code': 'INTERNAL_ERROR',
                'message': f'Failed to retrieve configuration: {str(e)}'
            }
        }), 500


@context_api_bp.route('/config', methods=['PUT'])
def update_config():
    """
    Update context configuration with validation.
    
    Request body:
        {
            "chat_message_limit": 20,
            "transcript_char_limit": 3000
        }
    
    Returns:
        JSON response with success status
    """
    try:
        data = request.get_json(force=True, silent=True)
        
        # Validate required fields
        if not data:
            return jsonify({
                'success': False,
                'error': {
                    'code': 'INVALID_REQUEST',
                    'message': 'Request body is required'
                }
            }), 400
        
        # Get current config as base
        current_config = context_service.get_config()
        
        # Update with provided values
        chat_limit = data.get('chat_message_limit', current_config.chat_message_limit)
        transcript_limit = data.get('transcript_char_limit', current_config.transcript_char_limit)
        
        # Create new config
        new_config = ContextConfig(
            chat_message_limit=chat_limit,
            transcript_char_limit=transcript_limit,
            updated_at=datetime.now(),
            updated_by='admin'
        )
        
        # Validate configuration
        is_valid, error_message = new_config.validate()
        if not is_valid:
            return jsonify({
                'success': False,
                'error': {
                    'code': 'INVALID_CONFIGURATION',
                    'message': error_message
                }
            }), 400
        
        # Update configuration
        context_service.update_config(new_config)
        
        logger.info(f"Configuration updated: chat_limit={chat_limit}, transcript_limit={transcript_limit}")
        
        return jsonify({
            'success': True,
            'config': new_config.to_dict(),
            'message': 'Configuration updated successfully'
        }), 200
        
    except ValueError as e:
        return jsonify({
            'success': False,
            'error': {
                'code': 'INVALID_CONFIGURATION',
                'message': str(e)
            }
        }), 400
    except Exception as e:
        logger.error(f"Failed to update configuration: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': {
                'code': 'INTERNAL_ERROR',
                'message': f'Failed to update configuration: {str(e)}'
            }
        }), 500


@context_api_bp.route('/export', methods=['POST'])
def export_context():
    """
    Export current context as JSON file.
    
    Returns:
        JSON file download with timestamped filename
    """
    try:
        # Get current context
        context = context_service.get_current_context()
        
        # Get current configuration
        config = context_service.get_config()
        
        # Build export data
        export_data = {
            'exported_at': datetime.now().isoformat(),
            'chat_messages': [msg.to_dict() for msg in context.chat_messages],
            'transcript': {
                'text': context.transcript_text,
                'segments': [seg.to_dict() for seg in context.transcript_segments],
                'total_chars': context.total_transcript_chars
            },
            'config': config.to_dict(),
            'metadata': {
                'total_chat_messages': context.total_chat_messages,
                'total_transcript_chars': context.total_transcript_chars,
                'export_version': '1.0'
            }
        }
        
        # Generate timestamped filename
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'context_export_{timestamp}.json'
        
        # Create JSON response with download headers
        response = Response(
            json.dumps(export_data, indent=2),
            mimetype='application/json',
            headers={
                'Content-Disposition': f'attachment; filename={filename}'
            }
        )
        
        logger.info(f"Context exported: {filename}")
        
        return response
        
    except Exception as e:
        logger.error(f"Failed to export context: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': {
                'code': 'INTERNAL_ERROR',
                'message': f'Failed to export context: {str(e)}'
            }
        }), 500


@context_api_bp.route('/clear-logs', methods=['GET'])
def get_clear_logs():
    """
    Get recent clear operation logs.
    
    Query parameters:
        limit: Maximum number of logs to retrieve (default: 50)
    
    Returns:
        JSON response with clear operation logs
    """
    try:
        # Get limit from query parameters
        limit = request.args.get('limit', 50, type=int)
        
        # Validate limit
        if limit < 1 or limit > 500:
            return jsonify({
                'success': False,
                'error': {
                    'code': 'INVALID_REQUEST',
                    'message': 'limit must be between 1 and 500'
                }
            }), 400
        
        # Get clear logs
        logs = context_service.get_clear_logs(limit)
        
        return jsonify({
            'success': True,
            'logs': [log.to_dict() for log in logs],
            'count': len(logs)
        }), 200
        
    except Exception as e:
        logger.error(f"Failed to get clear logs: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': {
                'code': 'INTERNAL_ERROR',
                'message': f'Failed to retrieve clear logs: {str(e)}'
            }
        }), 500


@context_api_bp.route('/stt/status', methods=['GET'])
def get_stt_status():
    """
    Get STT service connection status and health metrics.
    
    Returns:
        JSON response with STT service status including:
        - is_configured: Whether STT service is configured
        - is_listening: Whether client is actively listening
        - is_healthy: Current health check result
        - service_url: Configured service URL
        - last_connection_time: ISO timestamp of last successful connection
        - reconnect_count: Number of reconnection attempts
        - last_error: Last error message (if any)
        - max_reconnect_attempts: Maximum reconnection attempts allowed
    """
    try:
        # Check if STT client is configured
        if not stt_client:
            return jsonify({
                'success': True,
                'status': {
                    'is_configured': False,
                    'is_listening': False,
                    'is_healthy': False,
                    'service_url': None,
                    'last_connection_time': None,
                    'reconnect_count': 0,
                    'last_error': 'STT service not configured',
                    'max_reconnect_attempts': 0,
                    'message': 'STT service is not configured. Transcript features are unavailable.'
                }
            }), 200
        
        # Get status from STT client
        status = stt_client.get_status()
        status['is_configured'] = True
        
        # Add user-friendly message based on status
        if status['is_listening'] and status['is_healthy']:
            status['message'] = 'STT service is connected and healthy'
        elif status['is_listening'] and not status['is_healthy']:
            status['message'] = 'STT service is listening but health check failed'
        elif not status['is_listening'] and status['reconnect_count'] > 0:
            status['message'] = f'STT service disconnected. Reconnection attempt {status["reconnect_count"]}/{status["max_reconnect_attempts"]}'
        else:
            status['message'] = 'STT service is not connected'
        
        return jsonify({
            'success': True,
            'status': status
        }), 200
        
    except Exception as e:
        logger.error(f"Failed to get STT status: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': {
                'code': 'INTERNAL_ERROR',
                'message': f'Failed to retrieve STT status: {str(e)}'
            }
        }), 500


@context_api_bp.route('/stt/reconnect', methods=['POST'])
def reconnect_stt():
    """
    Manually trigger STT service reconnection.
    
    Returns:
        JSON response with reconnection result
    """
    try:
        # Check if STT client is configured
        if not stt_client:
            return jsonify({
                'success': False,
                'error': {
                    'code': 'NOT_CONFIGURED',
                    'message': 'STT service is not configured'
                }
            }), 400
        
        # Stop current connection if active
        if stt_client._is_listening:
            stt_client.stop_listening()
            logger.info("Stopped STT client for manual reconnection")
        
        # Attempt to start listening (which includes health check)
        stt_client.start_listening()
        
        # Get updated status
        status = stt_client.get_status()
        
        if status['is_listening'] and status['is_healthy']:
            logger.info("STT service reconnected successfully")
            return jsonify({
                'success': True,
                'message': 'STT service reconnected successfully',
                'status': status
            }), 200
        else:
            logger.warning("STT service reconnection failed")
            return jsonify({
                'success': False,
                'error': {
                    'code': 'RECONNECTION_FAILED',
                    'message': 'Failed to reconnect to STT service',
                    'details': status.get('last_error')
                },
                'status': status
            }), 503
        
    except Exception as e:
        logger.error(f"Failed to reconnect STT service: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': {
                'code': 'INTERNAL_ERROR',
                'message': f'Failed to reconnect STT service: {str(e)}'
            }
        }), 500
