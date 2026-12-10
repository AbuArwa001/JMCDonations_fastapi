import httpx
import logging
from typing import Any, Dict, Optional
from app.core.config import settings
from app.services.mpesa import mpesa_service

logger = logging.getLogger(__name__)


class MpesaB2BService:
    """Safaricom Daraja B2B (BusinessPayBill) settlement service."""

    def _clean(self, value: Optional[str], fallback: str, max_len: int) -> str:
        raw = (value or fallback).strip()
        cleaned = "".join(c for c in raw if c.isalnum() or c in " -_/").strip()
        return (cleaned or fallback)[:max_len]

    async def initiate_b2b_payment(
        self,
        amount: float,
        party_a: str,
        party_b: str,
        account_reference: str,
        remarks: str = "JMC Treasury Settlement",
        initiator_name: Optional[str] = None,
        security_credential: Optional[str] = None,
        consumer_key: Optional[str] = None,
        consumer_secret: Optional[str] = None,
        command_id: str = "BusinessPayBill",
    ) -> Dict[str, Any]:
        initiator = (initiator_name or settings.MPESA_INITIATOR_NAME or "").strip()
        credential = (security_credential or settings.MPESA_SECURITY_CREDENTIAL or "").strip()
        if not initiator or not credential:
            raise ValueError(
                "M-Pesa B2B credentials missing: configure MPESA_INITIATOR_NAME and "
                "MPESA_SECURITY_CREDENTIAL in backend .env or on the bank account."
            )

        base = (settings.MPESA_API_URL or "https://api.safaricom.co.ke").rstrip("/")
        token = await mpesa_service.get_access_token(consumer_key, consumer_secret)

        payload = {
            "Initiator": initiator,
            "SecurityCredential": credential,
            "CommandID": command_id,
            "SenderIdentifierType": "4",
            "RecieverIdentifierType": "4",
            "Amount": max(1, int(round(amount))),
            "PartyA": str(party_a).strip(),
            "PartyB": str(party_b).strip(),
            "AccountReference": self._clean(account_reference, "JMC", 32),
            "Remarks": self._clean(remarks, "JMC Treasury Settlement", 100),
            "QueueTimeOutURL": settings.MPESA_B2B_TIMEOUT_URL,
            "ResultURL": settings.MPESA_B2B_RESULT_URL,
        }

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{base}/mpesa/b2b/v1/paymentrequest",
                json=payload,
                headers={"Authorization": f"Bearer {token}"},
                timeout=30,
            )
            try:
                body = resp.json()
            except Exception:
                body = {"raw": resp.text}

            if resp.status_code >= 400:
                msg = body.get("errorMessage") or body.get("ResponseDescription") or resp.text
                logger.error("Daraja B2B HTTP %s: %s", resp.status_code, body)
                raise RuntimeError(f"Safaricom B2B rejected request: {msg}")

            if str(body.get("ResponseCode", "")) != "0":
                msg = body.get("ResponseDescription") or str(body)
                logger.error("Daraja B2B non-zero ResponseCode: %s", body)
                raise RuntimeError(f"Safaricom B2B error: {msg}")

            return body


mpesa_b2b_service = MpesaB2BService()
