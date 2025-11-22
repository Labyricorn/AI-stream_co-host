# Live Transaction Inspector

The Live Transaction Inspector is a Flask-based web application that creates a transparent, real-time monitoring system for AI interactions in a streaming environment. It acts as middleware between Streamer.bot (receiving Twitch chat commands), Ollama (AI processing), and the output back to Streamer.bot.

## Table of Contents

- [Features](#features)
- [Architecture](#architecture)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Configuration](#configuration)
- [Running the Application](#running-the-application)
- [API Documentation](#api-documentation)
- [Webhook Integration](#webhook-integration)
- [Streamer.bot Setup](#streamerbot-setup)
- [Ollama Setup](#ollama-setup)
- [Admin Dashboard](#admin-dashboard)
- [Testing](#testing)
- [Project Structure](#project-structure)
- [Troubleshooting](#troubleshooting)

## Features

- **Real-time visualization** of AI interaction pipeline
- **Complete transaction lifecycle tracking** from trigger to response
- **WebSocket-based live updates** to admin dashboard
- **SQLite database** for transaction history with automatic archival
- **RESTful API** for transaction queries and system health
- **Comprehensive error handling** with retry logic and exponential backoff
- **Property-based testing** for correctness guarantees
- **Responsive admin dashboard** with filtering and search capabilities

## Architecture

```
┌─────────────────┐
│  Streamer.bot   │
│  (Twitch Chat)  │
└────────┬────────┘
         │ HTTP POST (webhook)
         ▼
┌─────────────────────────────────────────────────────────┐
│                    Flask Backend                         │
│  ┌──────────────────────────────────────────────────┐  │
│  │           Transaction Pipeline                    │  │
│  │  1. Receive → 2. Assemble → 3. AI Call →        │  │
│  │  4. Format → 5. Send → 6. Store                  │  │
│  └──────────────────────────────────────────────────┘  │
│                                                          │
│  ┌──────────────┐  ┌──────────────┐  ┌─────────────┐  │
│  │   REST API   │  │  WebSocket   │  │   SQLite    │  │
│  │   Endpoints  │  │   Server     │  │   Database  │  │
│  └──────────────┘  └──────────────┘  └─────────────┘  │
└─────────────────────────────────────────────────────────┘
         │                      │
         │ HTTP POST            │ WebSocket
         ▼                      ▼
┌─────────────────┐    ┌──────────────────────┐
│  Streamer.bot   │    │  Admin Dashboard     │
│  (Send to Chat) │    │  (HTML/CSS/JS)       │
└─────────────────┘    └──────────────────────┘
         │
         ▼
┌─────────────────┐
│   Ollama API    │
│  (AI Service)   │
└─────────────────┘
```

### Component Architecture

The system follows a layered architecture:

1. **Web Layer**: Flask routes handling HTTP webhooks and serving static files
2. **Service Layer**: Business logic for transaction processing and AI communication
3. **Data Layer**: SQLite database with repository pattern for data access
4. **Real-time Layer**: WebSocket server for pushing updates to connected clients
5. **Integration Layer**: HTTP clients for Ollama and Streamer.bot APIs

## Prerequisites

- **Python 3.10+** installed on your system
- **Ollama** running locally or accessible via network (see [Ollama Setup](#ollama-setup))
- **Streamer.bot** installed and configured (see [Streamer.bot Setup](#streamerbot-setup))
- **Git** (optional, for version control)

## Installation

### 1. Clone or Download the Repository

```bash
git clone <repository-url>
cd live-transaction-inspector
```

### 2. Create Virtual Environment

**Important**: The virtual environment should be named after the project directory.

```bash
python -m venv live-transaction-inspector
```

### 3. Activate Virtual Environment

**Windows:**
```bash
live-transaction-inspector\Scripts\activate
```

**Unix/macOS:**
```bash
source live-transaction-inspector/bin/activate
```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure Environment Variables

Copy `.env.example` to `.env`:

```bash
# Windows
copy .env.example .env

# Unix/macOS
cp .env.example .env
```

Edit `.env` with your configuration (see [Configuration](#configuration) section).

### 6. Initialize Database

The database will be automatically created on first run. To manually initialize:

```bash
python -c "from repositories.transaction_repository import init_database; init_database('./data/transactions.db')"
```

## Configuration

All configuration is managed through environment variables in the `.env` file.

### Flask Configuration

```bash
# Secret key for Flask sessions (generate a secure random string)
SECRET_KEY=your-secret-key-here

# Port to run the application on
PORT=5000

# Debug mode (set to False in production)
DEBUG=False
```

### Database Configuration

```bash
# Path to SQLite database file
DATABASE_PATH=./data/transactions.db

# Maximum number of transactions to keep before archival
MAX_TRANSACTIONS=10000
```

### Ollama Configuration

```bash
# Ollama API endpoint
OLLAMA_API_URL=http://localhost:11434

# Model to use for AI generation
OLLAMA_MODEL=llama2

# Request timeout in seconds
OLLAMA_TIMEOUT=30

# Maximum retry attempts on failure
OLLAMA_MAX_RETRIES=3
```

### Streamer.bot Configuration

```bash
# Streamer.bot webhook URL for sending messages
STREAMERBOT_WEBHOOK_URL=http://localhost:7474/webhook

# Maximum message length for Twitch chat
STREAMERBOT_MAX_MESSAGE_LENGTH=500
```

### System Prompts

```bash
# Default system prompt for AI interactions
DEFAULT_SYSTEM_PROMPT=You are a helpful AI assistant for a Twitch stream. Keep responses concise and engaging.
```

### Command Configuration

```bash
# Command prefix for chat commands
COMMAND_PREFIX=!askbot
```

## Running the Application

### Development Mode

```bash
# Ensure virtual environment is activated
python app.py
```

The application will start on `http://localhost:5000` (or the port specified in `.env`).

### Production Mode

For production, use a WSGI server like **gunicorn** or **waitress**:

```bash
# Install gunicorn
pip install gunicorn

# Run with gunicorn
gunicorn -k geventwebsocket.gunicorn.workers.GeventWebSocketWorker -w 1 -b 0.0.0.0:5000 app:app
```

### Accessing the Admin Dashboard

Open your browser and navigate to:
```
http://localhost:5000
```

## API Documentation

### Base URL

```
http://localhost:5000/api
```

### Endpoints

#### 1. Get Recent Transactions

**GET** `/api/transactions`

Retrieve the most recent transactions.

**Query Parameters:**
- `limit` (optional, integer): Maximum number of transactions to return (default: 50, max: 1000)

**Response:**
```json
{
  "success": true,
  "count": 50,
  "transactions": [
    {
      "id": "uuid-string",
      "created_at": "2025-11-20T10:30:00Z",
      "status": "completed",
      "trigger_source": "twitch_chat",
      "trigger_user": "username",
      "trigger_message": "!askbot what is python?",
      "ai_response_raw": "Python is a high-level programming language...",
      "outbound_message": "Python is a high-level programming language...",
      "processing_duration_ms": 2500
    }
  ]
}
```

#### 2. Get Specific Transaction

**GET** `/api/transactions/:id`

Retrieve a specific transaction by ID.

**Response:**
```json
{
  "success": true,
  "transaction": {
    "id": "uuid-string",
    "created_at": "2025-11-20T10:30:00Z",
    "status": "completed",
    "trigger_source": "twitch_chat",
    "trigger_user": "username",
    "trigger_message": "!askbot what is python?",
    "system_prompt": "You are a helpful AI assistant...",
    "user_input": "what is python?",
    "final_prompt": "You are a helpful AI assistant...\n\nwhat is python?",
    "ai_response_raw": "Python is a high-level programming language...",
    "outbound_message": "Python is a high-level programming language...",
    "processing_duration_ms": 2500
  }
}
```

#### 3. Search Transactions

**GET** `/api/transactions/search`

Search transactions with filters.

**Query Parameters:**
- `text` (optional, string): Search text across all fields
- `trigger_source` (optional, string): Filter by trigger source
- `trigger_user` (optional, string): Filter by trigger user
- `status` (optional, string): Filter by status (pending, processing, completed, failed)
- `start_date` (optional, string): Filter by created_at >= start_date (ISO format)
- `end_date` (optional, string): Filter by created_at <= end_date (ISO format)
- `limit` (optional, integer): Maximum number of results (default: 100, max: 1000)

**Response:**
```json
{
  "success": true,
  "count": 10,
  "filters": {
    "text": "python",
    "trigger_source": "twitch_chat"
  },
  "transactions": [...]
}
```

#### 4. Health Check

**GET** `/api/health`

Check system health status.

**Response:**
```json
{
  "success": true,
  "status": "healthy",
  "components": {
    "api": true,
    "database": true,
    "ollama": true,
    "transaction_count": 1234
  }
}
```

### Error Response Format

All API endpoints return errors in a consistent format:

```json
{
  "success": false,
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable error message"
  }
}
```

## Webhook Integration

### Webhook Endpoint

**POST** `/webhook/streamerbot`

Receives triggers from Streamer.bot and initiates transaction processing.

### Request Format

```json
{
  "event": "chat_command",
  "user": "username",
  "message": "!askbot what is python?",
  "timestamp": "2025-11-20T10:30:00Z",
  "platform": "twitch"
}
```

**Required Fields:**
- `message` (string): The chat message containing the command

**Optional Fields:**
- `event` (string): Event type (default: "chat_command")
- `user` (string): Username who triggered the command
- `timestamp` (string): ISO 8601 timestamp
- `platform` (string): Platform name (default: "twitch")

### Response Format

**Success (202 Accepted):**
```json
{
  "success": true,
  "transaction_id": "uuid-string",
  "message": "Processing request"
}
```

**Error (400/500):**
```json
{
  "success": false,
  "error": {
    "code": "ERROR_CODE",
    "message": "Error description"
  }
}
```

## Streamer.bot Setup

### 1. Install Streamer.bot

Download and install Streamer.bot from [streamer.bot](https://streamer.bot).

### 2. Configure Incoming Webhook

In Streamer.bot, create an action that sends a webhook to the Live Transaction Inspector:

1. Create a new **Action**
2. Add a **Sub-Action** → **Core** → **HTTP Request**
3. Configure the HTTP Request:
   - **Method**: POST
   - **URL**: `http://localhost:5000/webhook/streamerbot`
   - **Headers**: `Content-Type: application/json`
   - **Body**:
     ```json
     {
       "event": "chat_command",
       "user": "%user%",
       "message": "%rawInput%",
       "timestamp": "%dateTimeUtc%",
       "platform": "twitch"
     }
     ```

### 3. Configure Chat Command Trigger

1. Create a **Trigger** → **Twitch** → **Chat Message**
2. Set the command to `!askbot` (or your configured `COMMAND_PREFIX`)
3. Link the trigger to the action created above

### 4. Configure Outbound Webhook (Receiving Responses)

The Live Transaction Inspector will send formatted AI responses back to Streamer.bot. Configure Streamer.bot to receive these:

1. Enable **HTTP Server** in Streamer.bot settings
2. Note the webhook URL (typically `http://localhost:7474/webhook`)
3. Update your `.env` file with this URL in `STREAMERBOT_WEBHOOK_URL`

## Ollama Setup

### 1. Install Ollama

Download and install Ollama from [ollama.ai](https://ollama.ai).

**Windows/macOS:**
- Download the installer from the website
- Run the installer and follow the prompts

**Linux:**
```bash
curl -fsSL https://ollama.ai/install.sh | sh
```

### 2. Download a Model

```bash
# Download the default model (llama2)
ollama pull llama2

# Or download a different model
ollama pull mistral
ollama pull codellama
```

### 3. Start Ollama Service

Ollama typically starts automatically after installation. To verify:

```bash
# Check if Ollama is running
curl http://localhost:11434/api/tags
```

If not running, start it:

```bash
ollama serve
```

### 4. Configure the Application

Update your `.env` file with the Ollama configuration:

```bash
OLLAMA_API_URL=http://localhost:11434
OLLAMA_MODEL=llama2  # or your chosen model
```

### 5. Test the Connection

You can test the Ollama connection using the health check endpoint:

```bash
curl http://localhost:5000/api/health
```

## Admin Dashboard

The admin dashboard provides real-time visualization of AI interactions.

### Features

- **Transaction List**: View all transactions in chronological order
- **Real-time Updates**: Automatic updates via WebSocket connection
- **Transaction Details**: Expand transactions to see full pipeline details:
  - Inbound Trigger (source, user, message)
  - Prompt Assembly (system prompt, user input, final prompt)
  - AI Response (raw response from Ollama)
  - Outbound Action (formatted message sent to chat)
  - Metadata (timestamps, processing duration)
- **Filtering**: Filter by text search, source type, and date range
- **Performance Indicators**: Slow transactions (>3s) are highlighted
- **Connection Status**: Visual indicator of WebSocket connection

### Accessing the Dashboard

Navigate to `http://localhost:5000` in your web browser.

### Dashboard Controls

- **Search**: Enter text to filter transactions across all fields
- **Source Filter**: Filter by trigger source (Twitch Chat, Manual, etc.)
- **Date Range**: Filter transactions by date range
- **Clear Filters**: Reset all filters to show all transactions
- **Expand/Collapse**: Click on a transaction to view full details

## Testing

### Running All Tests

```bash
# Run all tests with verbose output
pytest tests/ -v

# Run with coverage report
pytest tests/ --cov=. --cov-report=html
```

### Running Specific Test Types

```bash
# Run only unit tests
pytest tests/test_*.py -v

# Run only property-based tests
pytest tests/property_tests/ -v

# Run a specific test file
pytest tests/test_transaction_service.py -v
```

### Test Organization

- **Unit Tests**: Located in `tests/test_*.py` files
  - Test specific functionality and edge cases
  - Use mocking for external dependencies
  
- **Property-Based Tests**: Located in `tests/property_tests/`
  - Test universal properties across many inputs
  - Use Hypothesis for test generation
  - Each test runs minimum 100 iterations

### Test Coverage

Generate a coverage report:

```bash
pytest tests/ --cov=. --cov-report=html
open htmlcov/index.html  # View coverage report in browser
```

## Project Structure

```
live-transaction-inspector/
├── app.py                          # Flask application entry point
├── config.py                       # Configuration management
├── requirements.txt                # Python dependencies
├── .env.example                    # Environment variables template
├── .env                            # Your configuration (not in git)
├── README.md                       # This file
├── data/
│   └── transactions.db             # SQLite database (auto-created)
├── services/
│   ├── __init__.py
│   ├── transaction_service.py     # Transaction pipeline orchestration
│   └── prompt_service.py          # Prompt assembly logic
├── clients/
│   ├── __init__.py
│   ├── ollama_client.py           # Ollama API client
│   └── streamerbot_client.py      # Streamer.bot API client
├── repositories/
│   ├── __init__.py
│   └── transaction_repository.py  # Database access layer
├── models/
│   ├── __init__.py
│   └── transaction.py             # Data models
├── routes/
│   ├── __init__.py
│   ├── webhook.py                 # Webhook endpoints
│   └── api.py                     # REST API endpoints
├── websocket/
│   ├── __init__.py
│   └── socket_server.py           # WebSocket server
├── static/
│   ├── index.html                 # Admin dashboard HTML
│   ├── styles.css                 # Dashboard styles
│   └── js/
│       ├── app.js                 # Main application logic
│       ├── websocket.js           # WebSocket client
│       ├── transaction-list.js    # Transaction list component
│       ├── transaction-detail.js  # Transaction detail component
│       ├── filters.js             # Filter logic
│       └── utils.js               # Utility functions
└── tests/
    ├── __init__.py
    ├── test_*.py                  # Unit tests
    └── property_tests/
        ├── __init__.py
        └── test_*.py              # Property-based tests
```

## Troubleshooting

### Application Won't Start

**Issue**: `ModuleNotFoundError` or import errors

**Solution**: Ensure virtual environment is activated and dependencies are installed:
```bash
# Activate virtual environment
live-transaction-inspector\Scripts\activate  # Windows
source live-transaction-inspector/bin/activate  # Unix/macOS

# Reinstall dependencies
pip install -r requirements.txt
```

### Database Errors

**Issue**: Database file not found or permission errors

**Solution**: Ensure the `data/` directory exists and is writable:
```bash
mkdir data
python -c "from repositories.transaction_repository import init_database; init_database('./data/transactions.db')"
```

### Ollama Connection Failed

**Issue**: Health check shows Ollama as unavailable

**Solution**:
1. Verify Ollama is running: `curl http://localhost:11434/api/tags`
2. Check `OLLAMA_API_URL` in `.env` matches your Ollama installation
3. Ensure the model specified in `OLLAMA_MODEL` is downloaded: `ollama list`

### Streamer.bot Not Receiving Messages

**Issue**: AI responses not appearing in Twitch chat

**Solution**:
1. Verify `STREAMERBOT_WEBHOOK_URL` in `.env` is correct
2. Check Streamer.bot HTTP server is enabled and running
3. Review Streamer.bot logs for incoming webhook errors
4. Test the webhook manually:
   ```bash
   curl -X POST http://localhost:7474/webhook \
     -H "Content-Type: application/json" \
     -d '{"action":"send_chat_message","message":"Test message","platform":"twitch"}'
   ```

### WebSocket Connection Issues

**Issue**: Dashboard shows "Disconnected" status

**Solution**:
1. Check browser console for WebSocket errors
2. Ensure Flask-SocketIO is properly installed: `pip install flask-socketio`
3. Verify no firewall is blocking WebSocket connections
4. Try refreshing the dashboard page

### Slow Transaction Processing

**Issue**: Transactions taking longer than expected

**Solution**:
1. Check Ollama model performance (larger models are slower)
2. Verify `OLLAMA_TIMEOUT` is set appropriately in `.env`
3. Monitor system resources (CPU, memory)
4. Consider using a faster/smaller model for testing

### Tests Failing

**Issue**: Property-based tests failing with counterexamples

**Solution**:
1. Review the failing test output for the counterexample
2. Verify the test correctly implements the property from the design document
3. Check if the implementation matches the specification
4. Run specific test with verbose output: `pytest tests/property_tests/test_name.py -v -s`

## License

[Add your license here]

## Contributing

[Add contribution guidelines here]

## Support

For issues, questions, or contributions, please [open an issue](link-to-issues) on the project repository.
