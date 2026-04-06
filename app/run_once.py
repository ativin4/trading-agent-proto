import asyncio
import json

from services.mcp_runtime import groww_mcp_client
from services.workflow import MonitorController


async def main() -> None:
    controller = MonitorController()
    try:
        result = await controller.run_single_cycle()
        print(json.dumps(result, default=str))
    finally:
        await groww_mcp_client.close()


if __name__ == "__main__":
    asyncio.run(main())
