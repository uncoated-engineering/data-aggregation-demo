"""
Flask application for the data aggregation dashboard.

This module provides REST API endpoints and serves the frontend dashboard.
"""

import os
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from datetime import datetime

from app.tasks import (
    run_full_pipeline,
    get_pipeline_status,
    fetch_weather_data,
    fetch_news_data,
    fetch_stock_data,
    fetch_crypto_data
)

# Initialize Flask app
app = Flask(__name__, static_folder='static', static_url_path='')
CORS(app)  # Enable CORS for all routes

# Configuration
app.config['JSON_SORT_KEYS'] = False


@app.route('/')
def index():
    """Serve the main dashboard page."""
    return send_from_directory(app.static_folder, 'index.html')


@app.route('/api/health', methods=['GET'])
def health_check():
    """
    Health check endpoint.

    Returns:
        JSON response with health status
    """
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "data-aggregation-pipeline"
    })


@app.route('/api/pipeline/run', methods=['POST'])
def run_pipeline():
    """
    Trigger the data aggregation pipeline.

    This endpoint starts an async Celery task that fetches data
    from all sources in parallel.

    Returns:
        JSON response with task ID and status
    """
    try:
        # Start the pipeline task asynchronously
        task = run_full_pipeline.apply_async()

        return jsonify({
            "status": "started",
            "task_id": task.id,
            "message": "Pipeline execution started",
            "timestamp": datetime.utcnow().isoformat()
        }), 202  # 202 Accepted

    except Exception as e:
        return jsonify({
            "status": "error",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }), 500


@app.route('/api/pipeline/status', methods=['GET'])
def pipeline_status():
    """
    Get the status of the latest pipeline execution.

    Returns:
        JSON response with pipeline status and data
    """
    try:
        status = get_pipeline_status()
        return jsonify(status)

    except Exception as e:
        return jsonify({
            "status": "error",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }), 500


@app.route('/api/pipeline/task/<task_id>', methods=['GET'])
def get_task_status(task_id):
    """
    Get the status of a specific task.

    Args:
        task_id: Celery task ID

    Returns:
        JSON response with task status
    """
    from app.tasks import celery
    from celery.result import AsyncResult

    try:
        task = AsyncResult(task_id, app=celery)

        response = {
            "task_id": task_id,
            "status": task.state,
            "timestamp": datetime.utcnow().isoformat()
        }

        if task.ready():
            if task.successful():
                response["result"] = task.result
            else:
                response["error"] = str(task.info)

        return jsonify(response)

    except Exception as e:
        return jsonify({
            "status": "error",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }), 500


@app.route('/api/data/weather', methods=['GET'])
def get_weather():
    """
    Fetch weather data.

    Query parameters:
        - location: Location name (default: "New York City")
        - lat: Latitude (default: 40.7128)
        - lon: Longitude (default: -74.0060)

    Returns:
        JSON response with weather data
    """
    location = request.args.get('location', 'New York City')
    lat = float(request.args.get('lat', 40.7128))
    lon = float(request.args.get('lon', -74.0060))

    try:
        task = fetch_weather_data.apply_async(args=[location, lat, lon])
        result = task.get(timeout=30)
        return jsonify(result)

    except Exception as e:
        return jsonify({
            "status": "error",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }), 500


@app.route('/api/data/news', methods=['GET'])
def get_news():
    """
    Fetch news data.

    Query parameters:
        - topic: News topic (default: "technology")
        - max_items: Maximum articles (default: 10)

    Returns:
        JSON response with news data
    """
    topic = request.args.get('topic', 'technology')
    max_items = int(request.args.get('max_items', 10))

    try:
        task = fetch_news_data.apply_async(args=[topic, max_items])
        result = task.get(timeout=30)
        return jsonify(result)

    except Exception as e:
        return jsonify({
            "status": "error",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }), 500


@app.route('/api/data/stocks', methods=['GET'])
def get_stocks():
    """
    Fetch stock data.

    Query parameters:
        - symbol: Stock symbol (default: "AAPL")

    Returns:
        JSON response with stock data
    """
    symbol = request.args.get('symbol', 'AAPL')

    try:
        task = fetch_stock_data.apply_async(args=[symbol])
        result = task.get(timeout=30)
        return jsonify(result)

    except Exception as e:
        return jsonify({
            "status": "error",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }), 500


@app.route('/api/data/crypto', methods=['GET'])
def get_crypto():
    """
    Fetch cryptocurrency data.

    Query parameters:
        - coin_id: Coin ID (default: "bitcoin")

    Returns:
        JSON response with crypto data
    """
    coin_id = request.args.get('coin_id', 'bitcoin')

    try:
        task = fetch_crypto_data.apply_async(args=[coin_id])
        result = task.get(timeout=30)
        return jsonify(result)

    except Exception as e:
        return jsonify({
            "status": "error",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }), 500


@app.route('/api/data/all', methods=['GET'])
def get_all_data():
    """
    Get the latest data from all sources.

    This endpoint returns cached data from the most recent pipeline execution.

    Returns:
        JSON response with all data
    """
    try:
        status = get_pipeline_status()
        return jsonify(status)

    except Exception as e:
        return jsonify({
            "status": "error",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }), 500


@app.route('/api/model/documentation', methods=['GET'])
def get_model_documentation():
    """
    Get data model documentation.

    Returns:
        JSON response with model documentation
    """
    documentation = {
        "data_models": {
            "AggregatedDataPoint": {
                "description": "Base class for all aggregated data points",
                "fields": {
                    "id": "Unique identifier",
                    "data": "The actual data payload",
                    "lineage": "Data lineage information",
                    "freshness": "Data freshness information",
                    "metadata": "Additional metadata"
                }
            },
            "DataLineage": {
                "description": "Tracks the complete lineage of a data point",
                "fields": {
                    "source": "Original data source (weather/news/stocks/crypto)",
                    "fetched_at": "Timestamp when data was fetched",
                    "transformed_at": "Timestamp when data was transformed",
                    "transformation_type": "Type of transformation (raw/normalized/enriched/aggregated)",
                    "transformation_steps": "List of transformation operations applied",
                    "api_endpoint": "The API endpoint used to fetch data",
                    "cache_hit": "Whether data came from Redis cache"
                }
            },
            "DataFreshness": {
                "description": "Tracks data freshness and staleness",
                "fields": {
                    "last_updated": "Last update timestamp",
                    "update_frequency_seconds": "Expected update frequency",
                    "is_stale": "Whether data is considered stale",
                    "next_update_at": "Expected next update time",
                    "age_seconds": "Age of data in seconds"
                }
            }
        },
        "transformation_pipeline": [
            {
                "step": 1,
                "name": "Data Fetching",
                "description": "Fetch raw data from external APIs",
                "operations": [
                    "HTTP request to API endpoint",
                    "Response validation",
                    "Error handling and retries"
                ]
            },
            {
                "step": 2,
                "name": "Data Normalization",
                "description": "Normalize data into standard format",
                "operations": [
                    "Extract relevant fields",
                    "Convert units (temperature, currency, etc.)",
                    "Standardize timestamps to ISO format",
                    "Clean and validate data types"
                ]
            },
            {
                "step": 3,
                "name": "Data Enrichment",
                "description": "Add computed fields and metadata",
                "operations": [
                    "Calculate derived values (change %, indicators)",
                    "Add lineage tracking information",
                    "Add freshness metadata",
                    "Tag with source and category"
                ]
            },
            {
                "step": 4,
                "name": "Caching",
                "description": "Store in Redis with TTL",
                "operations": [
                    "Serialize to JSON",
                    "Store in Redis with appropriate TTL",
                    "Set cache keys for quick retrieval"
                ]
            }
        ],
        "data_sources": {
            "weather": {
                "api": "Open-Meteo",
                "endpoint": "https://api.open-meteo.com/v1/forecast",
                "update_frequency": "30 minutes",
                "data_points": ["temperature", "wind_speed", "weather_code", "conditions"]
            },
            "news": {
                "api": "Google News RSS",
                "endpoint": "https://news.google.com/rss",
                "update_frequency": "1 hour",
                "data_points": ["articles", "headlines", "publication_dates", "sources"]
            },
            "stocks": {
                "api": "Yahoo Finance",
                "endpoint": "https://query1.finance.yahoo.com/v8/finance/chart",
                "update_frequency": "5 minutes",
                "data_points": ["price", "change", "volume", "market_cap"]
            },
            "crypto": {
                "api": "CoinGecko",
                "endpoint": "https://api.coingecko.com/api/v3/simple/price",
                "update_frequency": "5 minutes",
                "data_points": ["price_usd", "market_cap", "24h_volume", "24h_change"]
            }
        }
    }

    return jsonify(documentation)


@app.errorhandler(404)
def not_found(error):
    """Handle 404 errors."""
    return jsonify({
        "status": "error",
        "error": "Not found",
        "timestamp": datetime.utcnow().isoformat()
    }), 404


@app.errorhandler(500)
def internal_error(error):
    """Handle 500 errors."""
    return jsonify({
        "status": "error",
        "error": "Internal server error",
        "timestamp": datetime.utcnow().isoformat()
    }), 500


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
