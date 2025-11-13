"""
API integrations for external data sources.

This module provides integration with public APIs for weather, news,
stock prices, and cryptocurrency data.
"""

import requests
from typing import Dict, List, Any, Optional
from datetime import datetime
import xml.etree.ElementTree as ET
from urllib.parse import quote


class APIIntegrationError(Exception):
    """Exception raised for API integration errors."""
    pass


class WeatherAPI:
    """
    Integration with Open-Meteo weather API.

    Free tier, no API key required.
    Documentation: https://open-meteo.com/
    """

    BASE_URL = "https://api.open-meteo.com/v1/forecast"

    @staticmethod
    def get_weather(latitude: float = 37.7749, longitude: float = -122.4194,
                    location_name: str = "San Francisco") -> Dict[str, Any]:
        """
        Fetch current weather data for a location.

        Args:
            latitude: Location latitude
            longitude: Location longitude
            location_name: Human-readable location name

        Returns:
            Dictionary containing weather data
        """
        try:
            params = {
                "latitude": latitude,
                "longitude": longitude,
                "current_weather": "true",
                "temperature_unit": "fahrenheit",
                "windspeed_unit": "mph"
            }

            response = requests.get(
                WeatherAPI.BASE_URL,
                params=params,
                timeout=10
            )
            response.raise_for_status()
            data = response.json()

            current = data.get("current_weather", {})

            return {
                "location": location_name,
                "latitude": latitude,
                "longitude": longitude,
                "temperature": current.get("temperature"),
                "temperature_unit": "°F",
                "windspeed": current.get("windspeed"),
                "windspeed_unit": "mph",
                "wind_direction": current.get("winddirection"),
                "weather_code": current.get("weathercode"),
                "weather_description": WeatherAPI._get_weather_description(
                    current.get("weathercode", 0)
                ),
                "time": current.get("time"),
                "fetched_at": datetime.utcnow().isoformat()
            }

        except requests.RequestException as e:
            raise APIIntegrationError(f"Weather API error: {str(e)}")

    @staticmethod
    def _get_weather_description(code: int) -> str:
        """Convert weather code to description."""
        weather_codes = {
            0: "Clear sky",
            1: "Mainly clear",
            2: "Partly cloudy",
            3: "Overcast",
            45: "Foggy",
            48: "Depositing rime fog",
            51: "Light drizzle",
            53: "Moderate drizzle",
            55: "Dense drizzle",
            61: "Slight rain",
            63: "Moderate rain",
            65: "Heavy rain",
            71: "Slight snow",
            73: "Moderate snow",
            75: "Heavy snow",
            77: "Snow grains",
            80: "Slight rain showers",
            81: "Moderate rain showers",
            82: "Violent rain showers",
            85: "Slight snow showers",
            86: "Heavy snow showers",
            95: "Thunderstorm",
            96: "Thunderstorm with slight hail",
            99: "Thunderstorm with heavy hail"
        }
        return weather_codes.get(code, "Unknown")


class NewsAPI:
    """
    Integration with Google News RSS feed.

    Free tier, no API key required.
    """

    BASE_URL = "https://news.google.com/rss"

    @staticmethod
    def get_news(topic: str = "technology", max_items: int = 10) -> Dict[str, Any]:
        """
        Fetch latest news articles for a topic.

        Args:
            topic: News topic to search for
            max_items: Maximum number of articles to return

        Returns:
            Dictionary containing news articles
        """
        try:
            # Use search parameter for topic
            url = f"{NewsAPI.BASE_URL}/search?q={quote(topic)}&hl=en-US&gl=US&ceid=US:en"

            response = requests.get(url, timeout=10)
            response.raise_for_status()

            # Parse XML
            root = ET.fromstring(response.content)

            # Extract articles
            articles = []
            for item in root.findall(".//item")[:max_items]:
                title = item.find("title")
                link = item.find("link")
                pub_date = item.find("pubDate")
                description = item.find("description")
                source = item.find("source")

                articles.append({
                    "title": title.text if title is not None else "",
                    "url": link.text if link is not None else "",
                    "published_at": pub_date.text if pub_date is not None else "",
                    "description": description.text if description is not None else "",
                    "source": source.text if source is not None else "Unknown"
                })

            return {
                "topic": topic,
                "article_count": len(articles),
                "articles": articles,
                "fetched_at": datetime.utcnow().isoformat()
            }

        except (requests.RequestException, ET.ParseError) as e:
            raise APIIntegrationError(f"News API error: {str(e)}")


class StockAPI:
    """
    Integration with Yahoo Finance API.

    Free tier, no API key required.
    """

    BASE_URL = "https://query1.finance.yahoo.com/v8/finance/chart"

    @staticmethod
    def get_stock_price(symbol: str = "AAPL") -> Dict[str, Any]:
        """
        Fetch current stock price and data.

        Args:
            symbol: Stock ticker symbol

        Returns:
            Dictionary containing stock data
        """
        try:
            url = f"{StockAPI.BASE_URL}/{symbol}"
            params = {
                "interval": "1d",
                "range": "1d"
            }

            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()

            chart = data.get("chart", {})
            result = chart.get("result", [{}])[0]
            meta = result.get("meta", {})
            quote = result.get("indicators", {}).get("quote", [{}])[0]

            current_price = meta.get("regularMarketPrice", 0)
            previous_close = meta.get("previousClose", 0)
            change = current_price - previous_close
            change_percent = (change / previous_close * 100) if previous_close else 0

            return {
                "symbol": symbol,
                "company_name": meta.get("longName", symbol),
                "currency": meta.get("currency", "USD"),
                "current_price": round(current_price, 2),
                "previous_close": round(previous_close, 2),
                "change": round(change, 2),
                "change_percent": round(change_percent, 2),
                "market_state": meta.get("marketState", "UNKNOWN"),
                "exchange": meta.get("exchangeName", "Unknown"),
                "volume": quote.get("volume", [0])[0] if quote.get("volume") else 0,
                "fetched_at": datetime.utcnow().isoformat()
            }

        except (requests.RequestException, KeyError, IndexError) as e:
            raise APIIntegrationError(f"Stock API error: {str(e)}")


class CryptoAPI:
    """
    Integration with CoinGecko API.

    Free tier, no API key required.
    Documentation: https://www.coingecko.com/en/api
    """

    BASE_URL = "https://api.coingecko.com/api/v3"

    @staticmethod
    def get_crypto_price(coin_id: str = "bitcoin") -> Dict[str, Any]:
        """
        Fetch current cryptocurrency price and data.

        Args:
            coin_id: Cryptocurrency ID (e.g., 'bitcoin', 'ethereum')

        Returns:
            Dictionary containing crypto data
        """
        try:
            # Get price data
            price_url = f"{CryptoAPI.BASE_URL}/simple/price"
            price_params = {
                "ids": coin_id,
                "vs_currencies": "usd",
                "include_24hr_change": "true",
                "include_market_cap": "true",
                "include_24hr_vol": "true"
            }

            price_response = requests.get(
                price_url,
                params=price_params,
                timeout=10
            )
            price_response.raise_for_status()
            price_data = price_response.json().get(coin_id, {})

            return {
                "coin_id": coin_id,
                "symbol": coin_id.upper(),
                "current_price_usd": price_data.get("usd", 0),
                "market_cap_usd": price_data.get("usd_market_cap", 0),
                "volume_24h_usd": price_data.get("usd_24h_vol", 0),
                "change_24h_percent": round(
                    price_data.get("usd_24h_change", 0), 2
                ),
                "fetched_at": datetime.utcnow().isoformat()
            }

        except (requests.RequestException, KeyError) as e:
            raise APIIntegrationError(f"Crypto API error: {str(e)}")


class DataAggregator:
    """
    Main aggregator class that orchestrates data fetching from all sources.
    """

    @staticmethod
    def fetch_all_data() -> Dict[str, Any]:
        """
        Fetch data from all sources.

        Returns:
            Dictionary containing data from all sources
        """
        results = {
            "execution_timestamp": datetime.utcnow().isoformat(),
            "sources": {}
        }

        # Weather data
        try:
            weather_data = WeatherAPI.get_weather(
                latitude=40.7128,
                longitude=-74.0060,
                location_name="New York City"
            )
            results["sources"]["weather"] = {
                "status": "success",
                "data": weather_data
            }
        except APIIntegrationError as e:
            results["sources"]["weather"] = {
                "status": "error",
                "error": str(e)
            }

        # News data
        try:
            news_data = NewsAPI.get_news(topic="technology", max_items=5)
            results["sources"]["news"] = {
                "status": "success",
                "data": news_data
            }
        except APIIntegrationError as e:
            results["sources"]["news"] = {
                "status": "error",
                "error": str(e)
            }

        # Stock data
        try:
            stock_data = StockAPI.get_stock_price(symbol="AAPL")
            results["sources"]["stocks"] = {
                "status": "success",
                "data": stock_data
            }
        except APIIntegrationError as e:
            results["sources"]["stocks"] = {
                "status": "error",
                "error": str(e)
            }

        # Crypto data
        try:
            crypto_data = CryptoAPI.get_crypto_price(coin_id="bitcoin")
            results["sources"]["crypto"] = {
                "status": "success",
                "data": crypto_data
            }
        except APIIntegrationError as e:
            results["sources"]["crypto"] = {
                "status": "error",
                "error": str(e)
            }

        return results
