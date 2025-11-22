"""
Live Transaction Inspector - Flask Application Entry Point

This is the main application file that initializes and runs the Flask web server
for the Live Transaction Inspector. It coordinates all components including:
- Database initialization
- Service layer setup
- WebSocket server for real-time updates
- REST API and webhook endpoints
- Static file serving for admin dashboard
"""
import os
import logging
from flask import Flask, send_from_directory
from flask_cors import CORS

from config import Config
from repositories.transaction_repository import init_database, TransactionRepository
from repositories.context_repository import ContextRepository
from services.transaction_service import TransactionService
from services.prompt_service import PromptService
from services.context_service import ContextService
from clients.ollama_client import OllamaClient
from clients.streamerbot_client import StreamerbotClient
from clients.stt_client import STTClient
from websocket.socket_server import SocketServer
from routes.webhook import webhook_bp, init_webhook
from routes.api import api_bp, init_api
from routes.context_api import context_api_bp, init_context_api


# Configure logging
logging.basicConfig(
    level=logging.INFO if not Config.DEBUG else logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def create_app() -> Flask:
    """
    Create and configure the Flask application.
    
    This factory function:
    1. Initializes the Flask app with configuration
    2. Sets up the database
    3. Initializes all service components
    4. Registers blueprints for API routes
    5. Configures WebSocket server
    6. Sets up static file serving
    
    Returns:
        Configured Flask application instance
    """
    # Validate configuration
    try:
        Config.validate()
        logger.info("Configuration validated successfully")
    except ValueError as e:
        logger.error(f"Configuration validation failed: {e}")
        raise
    
    # Create Flask app
    app = Flask(__name__, static_folder='static', static_url_path='/static')
    app.config['SECRET_KEY'] = Config.SECRET_KEY
    app.config['DEBUG'] = Config.DEBUG
    
    # Enable CORS for API endpoints
    CORS(app, resources={r"/api/*": {"origins": "*"}})
    
    logger.info("Flask application created")
    
    # Initialize database
    try:
        logger.info(f"Initializing database at {Config.DATABASE_PATH}")
        init_database(Config.DATABASE_PATH)
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        raise
    
    # Initialize components
    logger.info("Initializing application components...")
    
    # Create repositories
    repository = TransactionRepository(Config.DATABASE_PATH)
    context_repository = ContextRepository(Config.DATABASE_PATH)
    
    # Create clients
    ollama_client = OllamaClient(
        api_url=Config.OLLAMA_API_URL,
        model=Config.OLLAMA_MODEL,
        timeout=Config.OLLAMA_TIMEOUT,
        max_retries=Config.OLLAMA_MAX_RETRIES
    )
    
    streamerbot_client = StreamerbotClient(
        webhook_url=Config.STREAMERBOT_WEBHOOK_URL,
        max_message_length=Config.STREAMERBOT_MAX_MESSAGE_LENGTH
    )
    
    # Create STT client (optional - may not be configured)
    stt_client = None
    if hasattr(Config, 'STT_SERVICE_URL') and Config.STT_SERVICE_URL:
        try:
            stt_client = STTClient(
                service_url=Config.STT_SERVICE_URL,
                reconnect_delay_ms=getattr(Config, 'STT_RECONNECT_DELAY_MS', 5000),
                max_reconnect_attempts=getattr(Config, 'STT_MAX_RECONNECT_ATTEMPTS', 10)
            )
            logger.info(f"STT client initialized with service URL: {Config.STT_SERVICE_URL}")
        except Exception as e:
            logger.warning(f"Failed to initialize STT client: {e}")
    else:
        logger.info("STT service not configured - transcript features will be unavailable")
    
    # Create services
    prompt_service = PromptService(system_prompt=Config.DEFAULT_SYSTEM_PROMPT)
    
    # Initialize WebSocket server
    socket_server = SocketServer()
    socket_server.init_app(app)
    
    # Create context service with WebSocket support
    context_service = ContextService(
        repository=context_repository,
        socket_server=socket_server
    )
    
    # Create transaction service with all dependencies
    transaction_service = TransactionService(
        repository=repository,
        prompt_service=prompt_service,
        ollama_client=ollama_client,
        streamerbot_client=streamerbot_client,
        socket_server=socket_server
    )
    
    logger.info("All components initialized successfully")
    
    # Initialize and register blueprints
    init_webhook(transaction_service)
    init_api(transaction_service, ollama_client)
    init_context_api(context_service, stt_client)
    
    app.register_blueprint(webhook_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(context_api_bp)
    
    logger.info("Blueprints registered: webhook, api, context_api")
    
    # Route for serving admin dashboard
    @app.route('/')
    def index():
        """Serve the admin dashboard index page."""
        return send_from_directory('static', 'index.html')
    
    # Health check endpoint at root level
    @app.route('/health')
    def health():
        """Simple health check endpoint."""
        return {'status': 'ok', 'service': 'live-transaction-inspector'}, 200
    
    # Application startup handler
    @app.before_request
    def before_first_request():
        """Log first request to indicate server is ready."""
        if not hasattr(app, '_startup_logged'):
            logger.info("Application is ready to accept requests")
            app._startup_logged = True
    
    # Store components on app for access in other modules if needed
    app.transaction_service = transaction_service
    app.context_service = context_service
    app.socket_server = socket_server
    app.ollama_client = ollama_client
    app.stt_client = stt_client
    
    return app


def main():
    """
    Main entry point for running the application.
    Creates the app and starts the WebSocket server.
    """
    logger.info("=" * 60)
    logger.info("Live Transaction Inspector - Starting")
    logger.info("=" * 60)
    logger.info(f"Environment: {'Development' if Config.DEBUG else 'Production'}")
    logger.info(f"Port: {Config.PORT}")
    logger.info(f"Database: {Config.DATABASE_PATH}")
    logger.info(f"Ollama API: {Config.OLLAMA_API_URL}")
    logger.info(f"Streamer.bot: {Config.STREAMERBOT_WEBHOOK_URL}")
    logger.info("=" * 60)
    
    # Create application
    app = create_app()
    
    # Get socket server from app
    socket_server = app.socket_server
    
    # Run with WebSocket support
    try:
        logger.info(f"Starting server on 0.0.0.0:{Config.PORT}")
        socket_server.socketio.run(
            app,
            host='0.0.0.0',
            port=Config.PORT,
            debug=Config.DEBUG,
            use_reloader=Config.DEBUG,
            log_output=Config.DEBUG
        )
    except KeyboardInterrupt:
        logger.info("Received shutdown signal")
    except Exception as e:
        logger.error(f"Server error: {e}", exc_info=True)
        raise
    finally:
        logger.info("Live Transaction Inspector - Stopped")


if __name__ == '__main__':
    main()
