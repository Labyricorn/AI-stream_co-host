"""
REST API endpoints for transaction data access.
Provides endpoints for retrieving, searching, and monitoring transactions.
"""
import logging
from flask import Blueprint, request, jsonify
from typing import Optional
from services.transaction_service import TransactionService
from clients.ollama_client import OllamaClient

logger = logging.getLogger(__name__)


api_bp = Blueprint('api', __name__, url_prefix='/api')

# Initialize services (will be injected in app.py)
transaction_service = None
ollama_client = None


def init_api(service: TransactionService, ollama: OllamaClient):
    """
    Initialize API blueprint with required services.
    
    Args:
        service: TransactionService instance for transaction operations
        ollama: OllamaClient instance for health checks
    """
    global transaction_service, ollama_client
    transaction_service = service
    ollama_client = ollama


@api_bp.route('/transactions', methods=['GET'])
def get_transactions():
    """
    Get recent transactions.
    
    Query parameters:
        limit (int, optional): Maximum number of transactions to return (default: 50)
    
    Returns:
        JSON response with list of transactions
    """
    try:
        # Get limit parameter with default
        limit = request.args.get('limit', default=50, type=int)
        
        # Validate limit
        if limit < 1:
            return jsonify({
                'success': False,
                'error': {
                    'code': 'INVALID_PARAMETER',
                    'message': 'Limit must be a positive integer'
                }
            }), 400
        
        if limit > 1000:
            return jsonify({
                'success': False,
                'error': {
                    'code': 'INVALID_PARAMETER',
                    'message': 'Limit cannot exceed 1000'
                }
            }), 400
        
        # Get transactions
        transactions = transaction_service.get_recent_transactions(limit)
        
        # Convert to dict format
        transactions_data = [t.to_dict() for t in transactions]
        
        return jsonify({
            'success': True,
            'count': len(transactions_data),
            'transactions': transactions_data
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': {
                'code': 'INTERNAL_ERROR',
                'message': f'Failed to retrieve transactions: {str(e)}'
            }
        }), 500


@api_bp.route('/transactions/<transaction_id>', methods=['GET'])
def get_transaction(transaction_id: str):
    """
    Get specific transaction by ID.
    
    Args:
        transaction_id: Transaction ID from URL path
    
    Returns:
        JSON response with transaction data or 404 if not found
    """
    try:
        transaction = transaction_service.get_transaction(transaction_id)
        
        if not transaction:
            return jsonify({
                'success': False,
                'error': {
                    'code': 'NOT_FOUND',
                    'message': f'Transaction {transaction_id} not found'
                }
            }), 404
        
        return jsonify({
            'success': True,
            'transaction': transaction.to_dict()
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': {
                'code': 'INTERNAL_ERROR',
                'message': f'Failed to retrieve transaction: {str(e)}'
            }
        }), 500


@api_bp.route('/transactions/search', methods=['GET'])
def search_transactions():
    """
    Search transactions with filters.
    
    Query parameters:
        text (str, optional): Search text across all fields
        trigger_source (str, optional): Filter by trigger source
        trigger_user (str, optional): Filter by trigger user
        status (str, optional): Filter by status
        start_date (str, optional): Filter by created_at >= start_date (ISO format)
        end_date (str, optional): Filter by created_at <= end_date (ISO format)
        limit (int, optional): Maximum number of results (default: 100)
    
    Returns:
        JSON response with matching transactions
    """
    try:
        # Build filters from query parameters
        filters = {}
        
        if request.args.get('text'):
            filters['text'] = request.args.get('text')
        
        if request.args.get('trigger_source'):
            filters['trigger_source'] = request.args.get('trigger_source')
        
        if request.args.get('trigger_user'):
            filters['trigger_user'] = request.args.get('trigger_user')
        
        if request.args.get('status'):
            filters['status'] = request.args.get('status')
        
        if request.args.get('start_date'):
            filters['start_date'] = request.args.get('start_date')
        
        if request.args.get('end_date'):
            filters['end_date'] = request.args.get('end_date')
        
        # Get limit with default
        limit = request.args.get('limit', default=100, type=int)
        
        # Validate limit
        if limit < 1:
            return jsonify({
                'success': False,
                'error': {
                    'code': 'INVALID_PARAMETER',
                    'message': 'Limit must be a positive integer'
                }
            }), 400
        
        if limit > 1000:
            return jsonify({
                'success': False,
                'error': {
                    'code': 'INVALID_PARAMETER',
                    'message': 'Limit cannot exceed 1000'
                }
            }), 400
        
        filters['limit'] = limit
        
        # Search transactions
        transactions = transaction_service.search_transactions(filters)
        
        # Convert to dict format
        transactions_data = [t.to_dict() for t in transactions]
        
        return jsonify({
            'success': True,
            'count': len(transactions_data),
            'filters': {k: v for k, v in filters.items() if k != 'limit'},
            'transactions': transactions_data
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': {
                'code': 'INTERNAL_ERROR',
                'message': f'Failed to search transactions: {str(e)}'
            }
        }), 500


@api_bp.route('/health', methods=['GET'])
def health_check():
    """
    System health check endpoint.
    
    Checks:
    - API server status (always true if this endpoint responds)
    - Database connectivity
    - Ollama service availability
    
    Returns:
        JSON response with health status of all components
    """
    try:
        health_status = {
            'api': True,
            'database': False,
            'ollama': False
        }
        
        # Check database connectivity
        try:
            # Try to count transactions as a simple DB health check
            count = transaction_service.repository.count()
            health_status['database'] = True
            health_status['transaction_count'] = count
        except Exception as e:
            health_status['database_error'] = str(e)
        
        # Check Ollama service
        try:
            health_status['ollama'] = ollama_client.health_check()
        except Exception as e:
            health_status['ollama_error'] = str(e)
        
        # Determine overall health
        all_healthy = health_status['api'] and health_status['database'] and health_status['ollama']
        
        status_code = 200 if all_healthy else 503
        
        return jsonify({
            'success': all_healthy,
            'status': 'healthy' if all_healthy else 'degraded',
            'components': health_status
        }), status_code
        
    except Exception as e:
        return jsonify({
            'success': False,
            'status': 'unhealthy',
            'error': {
                'code': 'HEALTH_CHECK_FAILED',
                'message': f'Health check failed: {str(e)}'
            }
        }), 500
