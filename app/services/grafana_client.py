import logging
from typing import Any, Dict, Optional

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


class GrafanaService:
    def __init__(self) -> None:
        self.base_url = settings.grafana_base_url
        self._headers = (
            {"Authorization": f"Bearer {settings.grafana_api_token}"}
            if settings.grafana_api_token
            else {}
        )

    @property
    def _configured(self) -> bool:
        return bool(self.base_url and settings.grafana_api_token)

    async def get_interface_utilization(self, device: str, interface: str) -> Optional[float]:
        """Returns interface utilization percentage from Prometheus via Grafana proxy."""
        if not self._configured:
            logger.debug("Grafana not configured — skipping utilization query for %s/%s", device, interface)
            return None

        # Adjust the datasource UID and metric names to match your Prometheus setup
        query = (
            f'rate(ifHCOutOctets{{device="{device}",interface="{interface}"}}[5m])'
            f' * 8 / ignoring(job) ifHighSpeed{{device="{device}",interface="{interface}"}} / 1e6 * 100'
        )
        async with httpx.AsyncClient(headers=self._headers) as client:
            try:
                resp = await client.get(
                    f"{self.base_url}/api/datasources/proxy/1/api/v1/query",
                    params={"query": query},
                    timeout=10.0,
                )
                resp.raise_for_status()
                results = resp.json().get("data", {}).get("result", [])
                if results:
                    return round(float(results[0]["value"][1]), 2)
                return None
            except Exception as exc:
                logger.error("Grafana utilization query failed for %s/%s: %s", device, interface, exc)
                return None

    async def get_link_state(self, device: str, interface: str) -> Dict[str, Any]:
        """
        Returns operational link/LACP state from Prometheus SNMP metrics.
        Adapt the metric names to your SNMP collector (e.g., snmp_exporter labels).
        """
        if not self._configured:
            return {"status": "UNKNOWN", "details": "Grafana not configured"}

        query = f'ifOperStatus{{device="{device}",interface="{interface}"}}'
        async with httpx.AsyncClient(headers=self._headers) as client:
            try:
                resp = await client.get(
                    f"{self.base_url}/api/datasources/proxy/1/api/v1/query",
                    params={"query": query},
                    timeout=10.0,
                )
                resp.raise_for_status()
                results = resp.json().get("data", {}).get("result", [])
                if results:
                    # ifOperStatus: 1=up, 2=down, 3=testing, 7=lowerLayerDown
                    val = int(float(results[0]["value"][1]))
                    if val == 1:
                        return {"status": "UP", "details": "Interface operationally up"}
                    elif val == 2:
                        return {"status": "DOWN", "details": "Interface operationally down"}
                    else:
                        return {"status": "DEGRADED", "details": f"ifOperStatus={val}"}
                return {"status": "UNKNOWN", "details": "No SNMP data returned"}
            except Exception as exc:
                logger.error("Grafana link state query failed for %s/%s: %s", device, interface, exc)
                return {"status": "UNKNOWN", "details": str(exc)}
