from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_talisman import Talisman
import json
import os
import logging
from logging.handlers import RotatingFileHandler
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = Flask(__name__, static_folder='static')

# Configuration
app.config['MAX_CONTENT_LENGTH'] = 1 * 1024 * 1024  # 1MB max request size
app.config['JSON_SORT_KEYS'] = False

# Get environment
ENV = os.getenv('FLASK_ENV', 'development')
IS_PRODUCTION = ENV == 'production'

# Security Headers with Talisman (only in production)
if IS_PRODUCTION:
    csp = {
        'default-src': "'self'",
        'img-src': ["'self'", 'https://upload.wikimedia.org'],
        'style-src': ["'self'", "'unsafe-inline'"],  # Required for inline styles
        'script-src': ["'self'"],
        'font-src': "'self'",
        'connect-src': "'self'",
        'frame-ancestors': "'none'",
        'base-uri': "'self'",
        'form-action': "'self'"
    }

    Talisman(app,
             force_https=True,
             strict_transport_security=True,
             strict_transport_security_max_age=31536000,
             content_security_policy=csp,
             content_security_policy_nonce_in=['script-src'],
             x_content_type_options=True,
             x_frame_options='DENY',
             x_xss_protection=True,
             referrer_policy='strict-origin-when-cross-origin',
             feature_policy={
                 'geolocation': "'none'",
                 'camera': "'none'",
                 'microphone': "'none'"
             })

# CORS Configuration
if IS_PRODUCTION:
    # In production, only allow your specific domain
    allowed_origins = os.getenv('ALLOWED_ORIGINS', '').split(',')
    CORS(app, origins=allowed_origins, supports_credentials=False)
else:
    # In development, allow localhost
    CORS(app, origins=['http://localhost:5000', 'http://127.0.0.1:5000'])

# Rate Limiting
limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=["200 per day", "50 per hour"],
    storage_uri="memory://",
    strategy="fixed-window"
)

# Logging Configuration
if not os.path.exists('logs'):
    os.makedirs('logs')

# Security event logging
security_handler = RotatingFileHandler(
    'logs/security.log',
    maxBytes=10240000,  # 10MB
    backupCount=10
)
security_handler.setFormatter(logging.Formatter(
    '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
))
security_handler.setLevel(logging.WARNING)
app.logger.addHandler(security_handler)

# Application logging
file_handler = RotatingFileHandler(
    'logs/app.log',
    maxBytes=10240000,
    backupCount=10
)
file_handler.setFormatter(logging.Formatter(
    '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
))
file_handler.setLevel(logging.INFO)
app.logger.addHandler(file_handler)
app.logger.setLevel(logging.INFO)
app.logger.info('Presidents Calculator startup')

# Load presidents data once on startup
presidents_data = []

def load_presidents_data():
    """Load presidents data from JSON file into memory"""
    global presidents_data
    data_file = 'data/presidents.json'

    if not os.path.exists(data_file):
        app.logger.error(f"Presidents data file not found: {data_file}")
        raise FileNotFoundError(f"Presidents data file not found: {data_file}")

    try:
        with open(data_file, 'r', encoding='utf-8') as f:
            presidents_data = json.load(f)
        app.logger.info(f"Loaded {len(presidents_data)} presidents from {data_file}")
    except json.JSONDecodeError as e:
        app.logger.error(f"Invalid JSON in {data_file}: {e}")
        raise
    except Exception as e:
        app.logger.error(f"Error loading presidents data: {e}")
        raise

# Load data when the app starts
load_presidents_data()

# Custom error handlers to prevent information leakage
@app.errorhandler(400)
def bad_request(e):
    app.logger.warning(f"Bad request: {request.remote_addr} - {request.url}")
    return jsonify({'error': 'Bad request'}), 400

@app.errorhandler(404)
def not_found(e):
    app.logger.warning(f"Not found: {request.remote_addr} - {request.url}")
    return jsonify({'error': 'Resource not found'}), 404

@app.errorhandler(405)
def method_not_allowed(e):
    app.logger.warning(f"Method not allowed: {request.remote_addr} - {request.method} {request.url}")
    return jsonify({'error': 'Method not allowed'}), 405

@app.errorhandler(429)
def ratelimit_handler(e):
    app.logger.warning(f"Rate limit exceeded: {request.remote_addr} - {request.url}")
    return jsonify({'error': 'Rate limit exceeded. Please try again later.'}), 429

@app.errorhandler(500)
def internal_error(e):
    app.logger.error(f"Internal server error: {request.remote_addr} - {request.url} - {e}")
    return jsonify({'error': 'Internal server error'}), 500

@app.errorhandler(413)
def request_entity_too_large(e):
    app.logger.warning(f"Request too large: {request.remote_addr} - {request.url}")
    return jsonify({'error': 'Request too large'}), 413

@app.route('/')
def index():
    """Serve the main HTML page"""
    return send_from_directory('static', 'index.html')

@app.route('/static/<path:path>')
def serve_static(path):
    """Serve static files (CSS, JS)"""
    # Prevent directory traversal
    if '..' in path or path.startswith('/'):
        app.logger.warning(f"Directory traversal attempt: {request.remote_addr} - {path}")
        return jsonify({'error': 'Invalid path'}), 400
    return send_from_directory('static', path)

@app.route('/api/presidents-alive', methods=['GET'])
@limiter.limit("30 per minute")  # Specific rate limit for API endpoint
def presidents_alive():
    """
    Calculate the number of presidents alive during a given time period.

    Query Parameters:
        start_year (int): The start year of the query period
        end_year (int): The end year of the query period

    Returns:
        JSON object with count, query_range, and list of presidents
    """
    # Get query parameters
    start_year_str = request.args.get('start_year')
    end_year_str = request.args.get('end_year')

    # Log API request (without sensitive data)
    app.logger.info(f"API request from {request.remote_addr}: start_year={start_year_str}, end_year={end_year_str}")

    # Validate presence of parameters
    if start_year_str is None:
        app.logger.warning(f"Missing start_year from {request.remote_addr}")
        return jsonify({
            'error': "Missing required parameter: 'start_year'"
        }), 400

    if end_year_str is None:
        app.logger.warning(f"Missing end_year from {request.remote_addr}")
        return jsonify({
            'error': "Missing required parameter: 'end_year'"
        }), 400

    # Input length validation to prevent resource exhaustion
    if len(start_year_str) > 10 or len(end_year_str) > 10:
        app.logger.warning(f"Excessive input length from {request.remote_addr}")
        return jsonify({
            'error': "Invalid input: parameter too long"
        }), 400

    # Validate that parameters are integers
    try:
        start_year = int(start_year_str)
    except ValueError:
        app.logger.warning(f"Invalid start_year from {request.remote_addr}: {start_year_str}")
        return jsonify({
            'error': f"Invalid input: 'start_year' must be an integer"
        }), 400

    try:
        end_year = int(end_year_str)
    except ValueError:
        app.logger.warning(f"Invalid end_year from {request.remote_addr}: {end_year_str}")
        return jsonify({
            'error': f"Invalid input: 'end_year' must be an integer"
        }), 400

    # Validate logical range
    if end_year < start_year:
        return jsonify({
            'error': "Invalid input: 'end_year' must be greater than or equal to 'start_year'"
        }), 400

    # Validate reasonable year ranges
    if start_year < 1700 or start_year > 2100:
        return jsonify({
            'error': f"Invalid input: 'start_year' must be between 1700 and 2100"
        }), 400

    if end_year < 1700 or end_year > 2100:
        return jsonify({
            'error': f"Invalid input: 'end_year' must be between 1700 and 2100"
        }), 400

    # Prevent excessively large date ranges that could cause performance issues
    if (end_year - start_year) > 500:
        app.logger.warning(f"Excessive date range from {request.remote_addr}: {start_year}-{end_year}")
        return jsonify({
            'error': "Invalid input: date range too large (maximum 500 years)"
        }), 400

    # Calculate which presidents (current or former) were alive during the period
    alive_count = 0
    alive_presidents = []

    try:
        for president in presidents_data:
            # Extract birth and death years
            birth_year = int(president['dob'][:4])

            if president['dod'] is None:
                death_year = None
            else:
                death_year = int(president['dod'][:4])

            # Extract term start year
            term_start_year = int(president['term_start'][:4])

            # Check two conditions:
            # 1. They held office at some point before or during the query period
            # 2. They were alive during the query period

            # Condition 1: Held office before or during the period ended
            held_office_before_end = term_start_year <= end_year

            # Condition 2: Was alive during the period
            born_before_end = birth_year <= end_year

            if death_year is None:
                # Still living
                was_alive = born_before_end
            else:
                # Deceased - check if died after period started
                died_after_start = death_year >= start_year
                was_alive = born_before_end and died_after_start

            # Include if BOTH conditions are met
            if held_office_before_end and was_alive:
                alive_count += 1
                alive_presidents.append({
                    'name': president['name'],
                    'image_url': president['image_url']
                })

        # Return successful response
        return jsonify({
            'count': alive_count,
            'query_range': [start_year, end_year],
            'presidents': alive_presidents
        }), 200

    except Exception as e:
        app.logger.error(f"Error processing request from {request.remote_addr}: {e}")
        return jsonify({
            'error': 'Internal server error'
        }), 500

if __name__ == '__main__':
    # Never run with debug=True in production
    debug_mode = not IS_PRODUCTION
    app.run(
        debug=debug_mode,
        host='127.0.0.1',  # Only bind to localhost, use reverse proxy for public access
        port=5000,
        threaded=True
    )
