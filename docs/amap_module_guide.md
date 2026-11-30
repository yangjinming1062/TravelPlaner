# 高德地图 SDK

`backend.modules.amap.AMapSDK` 复用同一个异步 HTTP 客户端，提供地理编码、POI、路径规划、天气与静态地图服务。每个进程的高德请求频率由 `amap_max_requests_per_second` 控制。临时限流与连接失败按 `amap_retry_count` 和 `amap_retry_delay` 重试。若 Web 服务 Key 启用了数字签名，同时配置 `amap_security_key`。

```python
import asyncio
import httpx

from backend.config import load_settings
from backend.modules.amap import AMapSDK
from backend.modules.planning.enums import RoutePreference, Transport

async def main() -> None:
    async with httpx.AsyncClient() as client:
        sdk = AMapSDK(client, load_settings())
        origin = await sdk.geocoding.resolve(input("出发地 "))
        destination = await sdk.geocoding.resolve(input("目的地 "))
        route = await sdk.routing.driving(origin, destination, RoutePreference.BALANCED, Transport.CAR)
        print(route.meters, route.seconds)

asyncio.run(main())
```

| 属性 | 方法 |
| --- | --- |
| `geocoding` | `resolve` 地点解析，`reverse_geocode` 逆地理编码 |
| `search` | `text_search` 文本和分类检索，`nearby` 周边检索，`poi_detail` 地点详情，`polygon_search` 区域检索 |
| `routing` | `driving` 驾车，`public_transit` 铁路与长途客车，`local` 步行和骑行，`distance_matrix` 距离测量 |
| `weather` | `live` 实况，`forecast` 预报 |
| `staticmaps` | `generate` 获取地图图片字节 |

地图坐标使用 GCJ-02，经度在前。线路距离返回米，耗时返回秒。可用线路与费用依据由高德或已检索的交通资料提供。规划任务通过同一个 SDK 测量路线，也将地点搜索、地点详情、市内路线和天气工具提供给模型。有关调用参数和返回结构见 [高德路径规划](https://lbs.amap.com/api/webservice/guide/api/newroute)、[POI 搜索](https://lbs.amap.com/api/webservice/guide/api/newpoisearch) 和 [天气查询](https://lbs.amap.com/api/webservice/guide/api/weatherinfo/)。
