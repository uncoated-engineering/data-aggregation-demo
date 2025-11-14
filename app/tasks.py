"""
Celery tasks for asynchronous data aggregation.

This module defines Celery tasks that fetch and transform data
from various sources using async processing with Redis.
"""

import os
import json
from datetime import datetime, timedelta
from celery import Celery, group, chord
from celery.schedules import crontab
import redis

from app.integrations import (
    WeatherAPI, NewsAPI, StockAPI, CryptoAPI,
    APIIntegrationError, DataAggregator
)
from app.models import (
    WeatherData, NewsData, StockData, CryptoData,
    PipelineExecution, DataSource
)

# Initialize Celery
celery = Celery(
    'data_aggregation',
    broker=os.getenv('CELERY_BROKER_URL', 'redis://localhost:6379/0'),
    backend=os.getenv('CELERY_RESULT_BACKEND', 'redis://localhost:6379/0')
)

# Celery configuration
celery.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    task_time_limit=300,  # 5 minutes
    task_soft_time_limit=240,  # 4 minutes
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
)

# Celery Beat Schedule (periodic tasks)
celery.conf.beat_schedule = {
    'fetch-all-data-every-30-minutes': {
        'task': 'app.tasks.run_full_pipeline',
        'schedule': crontab(minute='*/30'),  # Every 30 minutes
    },
}

# Initialize Redis client
redis_client = redis.Redis.from_url(
    os.getenv('REDIS_URL', 'redis://localhost:6379/0'),
    decode_responses=True
)

# Cache TTL settings (in seconds)
CACHE_TTL = {
    'weather': 1800,   # 30 minutes
    'news': 3600,      # 1 hour
    'stocks': 300,     # 5 minutes
    'crypto': 300,     # 5 minutes
}


def cache_data(key: str, data: dict, ttl: int):
    """
    Cache data in Redis with TTL.

    Args:
        key: Cache key
        data: Data to cache
        ttl: Time to live in seconds
    """
    try:
        redis_client.setex(
            key,
            ttl,
            json.dumps(data, default=str)
        )
    except redis.RedisError as e:
        print(f"Redis cache error: {e}")


def get_cached_data(key: str) -> dict:
    """
    Get cached data from Redis.

    Args:
        key: Cache key

    Returns:
        Cached data or None if not found
    """
    try:
        cached = redis_client.get(key)
        if cached:
            return json.loads(cached)
    except (redis.RedisError, json.JSONDecodeError) as e:
        print(f"Redis retrieve error: {e}")
    return None


@celery.task(name='app.tasks.fetch_weather_data', bind=True)
def fetch_weather_data(self, location: str = "New York City",
                       latitude: float = 40.7128,
                       longitude: float = -74.0060):
    """
    Fetch weather data asynchronously.

    Args:
        location: Location name
        latitude: Location latitude
        longitude: Location longitude

    Returns:
        Weather data dictionary
    """
    cache_key = f"weather:{location}"

    # Check cache first
    cached = get_cached_data(cache_key)
    if cached:
        cached['cache_hit'] = True
        return cached

    try:
        # Fetch from API
        api_response = WeatherAPI.get_weather(
            latitude=latitude,
            longitude=longitude,
            location_name=location
        )

        # Create data model with lineage
        weather_data = WeatherData.from_api_response(
            api_response,
            location
        )
        weather_dict = weather_data.to_dict()
        weather_dict['cache_hit'] = False

        # Cache the result
        cache_data(cache_key, weather_dict, CACHE_TTL['weather'])

        return weather_dict

    except APIIntegrationError as e:
        return {
            "error": str(e),
            "source": "weather",
            "location": location
        }


@celery.task(name='app.tasks.fetch_news_data', bind=True)
def fetch_news_data(self, topic: str = "technology", max_items: int = 10):
    """
    Fetch news data asynchronously.

    Args:
        topic: News topic
        max_items: Maximum number of articles

    Returns:
        News data dictionary
    """
    cache_key = f"news:{topic}"

    # Check cache first
    cached = get_cached_data(cache_key)
    if cached:
        cached['cache_hit'] = True
        return cached

    try:
        # Fetch from API
        api_response = NewsAPI.get_news(
            topic=topic,
            max_items=max_items
        )

        # Create data model with lineage
        news_data = NewsData.from_api_response(api_response, topic)
        news_dict = news_data.to_dict()
        news_dict['cache_hit'] = False

        # Cache the result
        cache_data(cache_key, news_dict, CACHE_TTL['news'])

        return news_dict

    except APIIntegrationError as e:
        return {
            "error": str(e),
            "source": "news",
            "topic": topic
        }


@celery.task(name='app.tasks.fetch_stock_data', bind=True)
def fetch_stock_data(self, symbol: str = "AAPL"):
    """
    Fetch stock data asynchronously.

    Args:
        symbol: Stock ticker symbol

    Returns:
        Stock data dictionary
    """
    cache_key = f"stocks:{symbol}"

    # Check cache first
    cached = get_cached_data(cache_key)
    if cached:
        cached['cache_hit'] = True
        return cached

    try:
        # Fetch from API
        api_response = StockAPI.get_stock_price(symbol)

        # Create data model with lineage
        stock_data = StockData.from_api_response(api_response, symbol)
        stock_dict = stock_data.to_dict()
        stock_dict['cache_hit'] = False

        # Cache the result
        cache_data(cache_key, stock_dict, CACHE_TTL['stocks'])

        return stock_dict

    except APIIntegrationError as e:
        return {
            "error": str(e),
            "source": "stocks",
            "symbol": symbol
        }


@celery.task(name='app.tasks.fetch_crypto_data', bind=True)
def fetch_crypto_data(self, coin_id: str = "bitcoin"):
    """
    Fetch cryptocurrency data asynchronously.

    Args:
        coin_id: Cryptocurrency ID

    Returns:
        Crypto data dictionary
    """
    cache_key = f"crypto:{coin_id}"

    # Check cache first
    cached = get_cached_data(cache_key)
    if cached:
        cached['cache_hit'] = True
        return cached

    try:
        # Fetch from API
        api_response = CryptoAPI.get_crypto_price(coin_id)

        # Create data model with lineage
        crypto_data = CryptoData.from_api_response(api_response, coin_id)
        crypto_dict = crypto_data.to_dict()
        crypto_dict['cache_hit'] = False

        # Cache the result
        cache_data(cache_key, crypto_dict, CACHE_TTL['crypto'])

        return crypto_dict

    except APIIntegrationError as e:
        return {
            "error": str(e),
            "source": "crypto",
            "coin_id": coin_id
        }


@celery.task(name='app.tasks.process_pipeline_results', bind=True)
def process_pipeline_results(self, results, execution_id=None, started_at=None):
    """
    Process the results from parallel data fetching tasks.

    This is a callback task that runs after all fetch tasks complete.

    Args:
        results: List of results from fetch tasks
        execution_id: Pipeline execution ID
        started_at: Pipeline start time

    Returns:
        Pipeline execution summary
    """
    if not execution_id:
        execution_id = f"pipeline_{int(datetime.utcnow().timestamp())}"

    if not started_at:
        started_at = datetime.utcnow()
    elif isinstance(started_at, str):
        started_at = datetime.fromisoformat(started_at)

    # Create pipeline execution tracker
    execution = PipelineExecution(
        execution_id=execution_id,
        started_at=started_at,
        status="running"
    )

    try:
        # Process results
        aggregated_data = {
            "weather": results[0] if len(results) > 0 else None,
            "news": results[1] if len(results) > 1 else None,
            "stocks": results[2] if len(results) > 2 else None,
            "crypto": results[3] if len(results) > 3 else None,
        }

        # Update execution status
        execution.completed_at = datetime.utcnow()
        execution.status = "completed"
        execution.sources_processed = [
            k for k, v in aggregated_data.items() if v and 'error' not in v
        ]

        # Store execution metadata in Redis
        execution_key = f"pipeline_execution:{execution_id}"
        cache_data(execution_key, execution.to_dict(), 86400)  # 24 hours

        # Store latest data in Redis
        latest_key = "pipeline:latest"
        latest_data = {
            "execution": execution.to_dict(),
            "data": aggregated_data
        }
        cache_data(latest_key, latest_data, 86400)  # 24 hours

        return {
            "execution": execution.to_dict(),
            "data": aggregated_data
        }

    except Exception as e:
        execution.completed_at = datetime.utcnow()
        execution.status = "failed"
        execution.errors.append({
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        })

        # Store execution metadata even on failure
        execution_key = f"pipeline_execution:{execution_id}"
        cache_data(execution_key, execution.to_dict(), 86400)

        return {
            "execution": execution.to_dict(),
            "error": str(e)
        }


@celery.task(name='app.tasks.run_full_pipeline', bind=True)
def run_full_pipeline(self):
    """
    Run the complete data aggregation pipeline.

    This task orchestrates fetching data from all sources in parallel
    using Celery's chord pattern to coordinate async tasks.

    Returns:
        Pipeline execution task ID
    """
    execution_id = f"pipeline_{int(datetime.utcnow().timestamp())}"
    started_at = datetime.utcnow().isoformat()

    # Create initial execution record
    execution = PipelineExecution(
        execution_id=execution_id,
        started_at=datetime.fromisoformat(started_at),
        status="running"
    )

    execution_key = f"pipeline_execution:{execution_id}"
    cache_data(execution_key, execution.to_dict(), 86400)

    # Execute all tasks in parallel using chord
    # The chord will call process_pipeline_results when all tasks complete
    callback = process_pipeline_results.s(
        execution_id=execution_id,
        started_at=started_at
    )

    job = chord([
        fetch_weather_data.s("New York City", 40.7128, -74.0060),
        fetch_news_data.s("technology", 10),
        fetch_stock_data.s("AAPL"),
        fetch_crypto_data.s("bitcoin"),
    ])(callback)

    return {
        "execution_id": execution_id,
        "status": "running",
        "task_id": job.id,
        "started_at": started_at
    }


@celery.task(name='app.tasks.get_pipeline_status')
def get_pipeline_status():
    """
    Get the status of the latest pipeline execution.

    Returns:
        Latest pipeline execution data
    """
    latest_key = "pipeline:latest"
    latest_data = get_cached_data(latest_key)

    if latest_data:
        return latest_data

    return {
        "status": "no_data",
        "message": "No pipeline execution found. Run the pipeline first."
    }
