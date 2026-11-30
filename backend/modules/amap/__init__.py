import httpx

from backend.config import Settings

from .client import AmapClient
from .services.geocoding import GeocodingService
from .services.routing import RoutingService
from .services.search import SearchService
from .services.staticmaps import StaticMapsService
from .services.weather import WeatherService


class AMapSDK:
    """Share a single authenticated and rate-limited client across map services."""

    def __init__(self, client: httpx.AsyncClient, settings: Settings):
        self.client = AmapClient(client, settings)
        self.search = SearchService(self.client)
        self.geocoding = GeocodingService(self.client, self.search)
        self.routing = RoutingService(self.client)
        self.weather = WeatherService(self.client)
        self.staticmaps = StaticMapsService(self.client)
