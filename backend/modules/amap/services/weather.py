from ..client import AmapClient, objects


class WeatherService:
    def __init__(self, client: AmapClient):
        self.client = client

    async def forecast(self, adcode: str) -> list[dict]:
        response = await self.client.get("/v3/weather/weatherInfo", city=adcode, extensions="all")
        return [
            {key: day[key] for key in ("date", "dayweather", "nightweather", "daytemp", "nighttemp") if key in day}
            for forecast in objects(response.get("forecasts"))
            for day in objects(forecast.get("casts"))
        ]

    async def live(self, adcode: str) -> dict:
        response = await self.client.get("/v3/weather/weatherInfo", city=adcode, extensions="base")
        return next(iter(objects(response.get("lives"))), {})
