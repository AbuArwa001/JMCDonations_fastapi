import asyncio, base64, logging, time
from datetime import datetime
from typing import Dict, Optional, Tuple
import httpx
from app.core.config import settings

logger = logging.getLogger(__name__)
TOKEN_TTL_SECONDS = 3000  # 50 minutes (Safaricom tokens expire at 3599s)


class MpesaService:
    def __init__(self):
        self.consumer_key = settings.MPESA_CONSUMER_KEY
        self.consumer_secret = settings.MPESA_CONSUMER_SECRET
        self.base_url = (settings.MPESA_API_URL or "").rstrip("/")
        self.passkey = settings.MPESA_PASSKEY
        self.shortcode = settings.MPESA_SHORTCODE
        self._token_cache: Dict[Tuple[str, str], Tuple[str, float]] = {}
        self._token_lock = asyncio.Lock()

    async def get_access_token(
        self, consumer_key: Optional[str] = None, consumer_secret: Optional[str] = None, force_refresh: bool = False
    ) -> str:
        ck, cs = (consumer_key or self.consumer_key or "").strip(), (consumer_secret or self.consumer_secret or "").strip()
        cache_key = (ck, cs)
        now = time.monotonic()
        if not force_refresh:
            cached = self._token_cache.get(cache_key)
            if cached and cached[1] > now:
                return cached[0]

        async with self._token_lock:
            now = time.monotonic()
            if not force_refresh:
                cached = self._token_cache.get(cache_key)
                if cached and cached[1] > now:
                    return cached[0]
            base = self.base_url or "https://api.safaricom.co.ke"
            async with httpx.AsyncClient() as client:
                resp = await client.get(f"{base}/oauth/v1/generate?grant_type=client_credentials", auth=(ck, cs), timeout=15)
                resp.raise_for_status()
                data = resp.json()
                token = data.get("access_token")
                if not token:
                    raise ValueError("Failed to obtain M-Pesa token")
                expires_in = int(data.get("expires_in", 3599))
                ttl = max(60, min(TOKEN_TTL_SECONDS, expires_in - 120))
                self._token_cache[cache_key] = (token, time.monotonic() + ttl)
                return token

    def _generate_password(self, shortcode: str, passkey: str, timestamp: str) -> str:
        return base64.b64encode(f"{shortcode}{passkey}{timestamp}".encode()).decode()

    async def _post_daraja(self, path: str, payload: dict, ck: Optional[str], cs: Optional[str], timeout: int = 30) -> dict:
        base = self.base_url or "https://api.safaricom.co.ke"
        token = await self.get_access_token(ck, cs)
        async with httpx.AsyncClient() as client:
            resp = await client.post(f"{base}{path}", json=payload, headers={"Authorization": f"Bearer {token}"}, timeout=timeout)
            if resp.status_code == 401:
                token = await self.get_access_token(ck, cs, force_refresh=True)
                resp = await client.post(f"{base}{path}", json=payload, headers={"Authorization": f"Bearer {token}"}, timeout=timeout)
            resp.raise_for_status()
            return resp.json()

    async def initiate_stk_push(
        self, phone_number: str, amount: float, reference: str, description: str,
        shortcode: Optional[str] = None, passkey: Optional[str] = None,
        consumer_key: Optional[str] = None, consumer_secret: Optional[str] = None,
    ):
        sc, pk = shortcode or self.shortcode, passkey or self.passkey
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        password = self._generate_password(sc, pk, timestamp)
        clean_ref = "".join(c for c in reference if c.isalnum() or c in "-_")[:12] if reference else "JamiaWaqf"
        clean_desc = "".join(c for c in description if c.isalnum() or c in " -_")[:30] if description else "Donation"
        payload = {
            "BusinessShortCode": sc, "Password": password, "Timestamp": timestamp,
            "TransactionType": "CustomerPayBillOnline", "Amount": max(1, int(round(amount))),
            "PhoneNumber": phone_number, "PartyA": phone_number, "PartyB": sc,
            "CallBackURL": settings.MPESA_CALLBACK_URL, "AccountReference": clean_ref,
            "TransactionDesc": clean_desc,
        }
        return await self._post_daraja("/mpesa/stkpush/v1/processrequest", payload, consumer_key, consumer_secret, timeout=30)

    async def query_stk_status(
        self, checkout_request_id: str, shortcode: Optional[str] = None, passkey: Optional[str] = None,
        consumer_key: Optional[str] = None, consumer_secret: Optional[str] = None,
    ):
        sc, pk = shortcode or self.shortcode, passkey or self.passkey
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        password = self._generate_password(sc, pk, timestamp)
        payload = {"BusinessShortCode": sc, "Password": password, "Timestamp": timestamp, "CheckoutRequestID": checkout_request_id}
        return await self._post_daraja("/mpesa/stkpushquery/v1/query", payload, consumer_key, consumer_secret, timeout=15)


mpesa_service = MpesaService()
