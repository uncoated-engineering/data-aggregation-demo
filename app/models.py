"""
Data models with lineage and freshness tracking.

This module defines the data structures for storing aggregated data
from multiple sources with complete lineage information.
"""

from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Dict, List, Any, Optional
from enum import Enum


class DataSource(Enum):
    """Enumeration of supported data sources."""
    WEATHER = "weather"
    NEWS = "news"
    STOCKS = "stocks"
    CRYPTO = "crypto"


class TransformationType(Enum):
    """Types of transformations applied to data."""
    RAW = "raw"
    NORMALIZED = "normalized"
    ENRICHED = "enriched"
    AGGREGATED = "aggregated"


@dataclass
class DataLineage:
    """
    Tracks the complete lineage of a data point.

    Attributes:
        source: Original data source
        fetched_at: When the data was fetched
        transformed_at: When the data was last transformed
        transformation_type: Type of transformation applied
        transformation_steps: List of transformation operations
        api_endpoint: The API endpoint used
        cache_hit: Whether data came from cache
    """
    source: DataSource
    fetched_at: datetime
    transformed_at: Optional[datetime] = None
    transformation_type: TransformationType = TransformationType.RAW
    transformation_steps: List[str] = field(default_factory=list)
    api_endpoint: str = ""
    cache_hit: bool = False

    def to_dict(self) -> Dict:
        """Convert lineage to dictionary."""
        return {
            "source": self.source.value,
            "fetched_at": self.fetched_at.isoformat(),
            "transformed_at": self.transformed_at.isoformat() if self.transformed_at else None,
            "transformation_type": self.transformation_type.value,
            "transformation_steps": self.transformation_steps,
            "api_endpoint": self.api_endpoint,
            "cache_hit": self.cache_hit
        }


@dataclass
class DataFreshness:
    """
    Tracks data freshness and staleness.

    Attributes:
        last_updated: Last update timestamp
        update_frequency_seconds: Expected update frequency
        is_stale: Whether data is considered stale
        next_update_at: Expected next update time
    """
    last_updated: datetime
    update_frequency_seconds: int
    is_stale: bool = False
    next_update_at: Optional[datetime] = None

    def to_dict(self) -> Dict:
        """Convert freshness to dictionary."""
        return {
            "last_updated": self.last_updated.isoformat(),
            "update_frequency_seconds": self.update_frequency_seconds,
            "is_stale": self.is_stale,
            "next_update_at": self.next_update_at.isoformat() if self.next_update_at else None,
            "age_seconds": (datetime.utcnow() - self.last_updated).total_seconds()
        }


@dataclass
class AggregatedDataPoint:
    """
    Base class for all aggregated data points.

    Attributes:
        id: Unique identifier
        data: The actual data payload
        lineage: Data lineage information
        freshness: Data freshness information
        metadata: Additional metadata
    """
    id: str
    data: Dict[str, Any]
    lineage: DataLineage
    freshness: DataFreshness
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        """Convert data point to dictionary."""
        return {
            "id": self.id,
            "data": self.data,
            "lineage": self.lineage.to_dict(),
            "freshness": self.freshness.to_dict(),
            "metadata": self.metadata
        }


@dataclass
class WeatherData(AggregatedDataPoint):
    """Weather data with location information."""

    @staticmethod
    def from_api_response(response: Dict, location: str) -> 'WeatherData':
        """Create WeatherData from API response."""
        now = datetime.utcnow()

        lineage = DataLineage(
            source=DataSource.WEATHER,
            fetched_at=now,
            transformed_at=now,
            transformation_type=TransformationType.NORMALIZED,
            transformation_steps=[
                "Extract temperature from API response",
                "Convert temperature units",
                "Normalize weather conditions"
            ],
            api_endpoint="https://api.open-meteo.com/v1/forecast"
        )

        freshness = DataFreshness(
            last_updated=now,
            update_frequency_seconds=1800,  # 30 minutes
            next_update_at=datetime.fromtimestamp(now.timestamp() + 1800)
        )

        return WeatherData(
            id=f"weather_{location}_{int(now.timestamp())}",
            data=response,
            lineage=lineage,
            freshness=freshness,
            metadata={"location": location}
        )


@dataclass
class NewsData(AggregatedDataPoint):
    """News data with topic information."""

    @staticmethod
    def from_api_response(response: Dict, topic: str) -> 'NewsData':
        """Create NewsData from API response."""
        now = datetime.utcnow()

        lineage = DataLineage(
            source=DataSource.NEWS,
            fetched_at=now,
            transformed_at=now,
            transformation_type=TransformationType.ENRICHED,
            transformation_steps=[
                "Extract articles from RSS feed",
                "Parse publication dates",
                "Extract and clean article text",
                "Add sentiment indicators"
            ],
            api_endpoint="https://news.google.com/rss"
        )

        freshness = DataFreshness(
            last_updated=now,
            update_frequency_seconds=3600,  # 1 hour
            next_update_at=datetime.fromtimestamp(now.timestamp() + 3600)
        )

        return NewsData(
            id=f"news_{topic}_{int(now.timestamp())}",
            data=response,
            lineage=lineage,
            freshness=freshness,
            metadata={"topic": topic}
        )


@dataclass
class StockData(AggregatedDataPoint):
    """Stock market data with symbol information."""

    @staticmethod
    def from_api_response(response: Dict, symbol: str) -> 'StockData':
        """Create StockData from API response."""
        now = datetime.utcnow()

        lineage = DataLineage(
            source=DataSource.STOCKS,
            fetched_at=now,
            transformed_at=now,
            transformation_type=TransformationType.AGGREGATED,
            transformation_steps=[
                "Fetch latest price data",
                "Calculate price changes",
                "Compute technical indicators",
                "Aggregate daily statistics"
            ],
            api_endpoint="https://query1.finance.yahoo.com/v8/finance/chart"
        )

        freshness = DataFreshness(
            last_updated=now,
            update_frequency_seconds=300,  # 5 minutes
            next_update_at=datetime.fromtimestamp(now.timestamp() + 300)
        )

        return StockData(
            id=f"stock_{symbol}_{int(now.timestamp())}",
            data=response,
            lineage=lineage,
            freshness=freshness,
            metadata={"symbol": symbol}
        )


@dataclass
class CryptoData(AggregatedDataPoint):
    """Cryptocurrency data with coin information."""

    @staticmethod
    def from_api_response(response: Dict, symbol: str) -> 'CryptoData':
        """Create CryptoData from API response."""
        now = datetime.utcnow()

        lineage = DataLineage(
            source=DataSource.CRYPTO,
            fetched_at=now,
            transformed_at=now,
            transformation_type=TransformationType.NORMALIZED,
            transformation_steps=[
                "Fetch cryptocurrency price",
                "Normalize price data",
                "Calculate 24h change percentage",
                "Extract market cap data"
            ],
            api_endpoint="https://api.coingecko.com/api/v3/simple/price"
        )

        freshness = DataFreshness(
            last_updated=now,
            update_frequency_seconds=300,  # 5 minutes
            next_update_at=datetime.fromtimestamp(now.timestamp() + 300)
        )

        return CryptoData(
            id=f"crypto_{symbol}_{int(now.timestamp())}",
            data=response,
            lineage=lineage,
            freshness=freshness,
            metadata={"symbol": symbol}
        )


@dataclass
class PipelineExecution:
    """
    Tracks pipeline execution metadata.

    Attributes:
        execution_id: Unique execution identifier
        started_at: When execution started
        completed_at: When execution completed
        status: Execution status
        sources_processed: List of sources processed
        errors: Any errors encountered
    """
    execution_id: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    status: str = "running"
    sources_processed: List[str] = field(default_factory=list)
    errors: List[Dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> Dict:
        """Convert execution to dictionary."""
        return {
            "execution_id": self.execution_id,
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "status": self.status,
            "sources_processed": self.sources_processed,
            "errors": self.errors,
            "duration_seconds": (
                (self.completed_at - self.started_at).total_seconds()
                if self.completed_at else None
            )
        }
