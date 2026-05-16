import logging
from typing import List, Optional

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


class JiraService:
    def __init__(self) -> None:
        self.base_url = settings.jira_base_url
        self._auth = (
            (settings.jira_email, settings.jira_api_token)
            if settings.jira_email and settings.jira_api_token
            else None
        )

    @property
    def _configured(self) -> bool:
        return bool(self._auth and self.base_url)

    async def get_open_tickets_for_circuit(self, circuit_id: str) -> List[str]:
        """Searches Jira for open issues referencing the given circuit ID."""
        if not self._configured:
            logger.debug("Jira not configured — skipping ticket lookup for %s", circuit_id)
            return []

        jql = f'text ~ "{circuit_id}" AND status not in (Done, Closed, Resolved) ORDER BY created DESC'
        async with httpx.AsyncClient() as client:
            try:
                resp = await client.get(
                    f"{self.base_url}/rest/api/3/search",
                    auth=self._auth,
                    params={"jql": jql, "fields": "key,summary,status,priority", "maxResults": 10},
                    timeout=10.0,
                )
                resp.raise_for_status()
                return [issue["key"] for issue in resp.json().get("issues", [])]
            except Exception as exc:
                logger.error("Jira ticket lookup failed for %s: %s", circuit_id, exc)
                return []

    async def get_loa_attachment_url(self, turnup_ticket_key: str) -> Optional[str]:
        """POC Phase: Returns the download URL of the LOA attachment on the turnup ticket."""
        if not self._configured:
            return None

        async with httpx.AsyncClient() as client:
            try:
                resp = await client.get(
                    f"{self.base_url}/rest/api/3/issue/{turnup_ticket_key}",
                    auth=self._auth,
                    params={"fields": "attachment"},
                    timeout=10.0,
                )
                resp.raise_for_status()
                attachments = resp.json().get("fields", {}).get("attachment", [])
                for att in attachments:
                    if "loa" in att.get("filename", "").lower():
                        return att.get("content")
                return None
            except Exception as exc:
                logger.error("LOA fetch failed for %s: %s", turnup_ticket_key, exc)
                return None

    async def create_outage_ticket(self, circuit_id: str, current_failure: str) -> str:
        """Phase 2: Auto-triages and creates a Jira incident for the given circuit failure."""
        raise NotImplementedError("Phase 2 — not yet implemented")
