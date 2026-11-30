import aiohttp
import logging
from config import WALLET_ADDRESS, HELIUS_API_KEY

logger = logging.getLogger(__name__)


async def verify_solana_payment(tx_hash: str, expected_amount: float) -> dict:
    """
    Verify Solana transaction.
    Returns: {"success": bool, "message": str}
    """
    tx_hash = tx_hash.strip()

    if len(tx_hash) < 60:
        return {"success": False, "message": "Invalid transaction signature length."}

    # Prefer Helius if API key is provided
    if HELIUS_API_KEY:
        url = f"https://api.helius.xyz/v0/transactions/?api-key={HELIUS_API_KEY}"
        payload = {"transactions": [tx_hash]}

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload, timeout=15) as resp:
                    if resp.status != 200:
                        return {"success": False, "message": "Could not fetch transaction."}

                    data = await resp.json()
                    if not data:
                        return {"success": False, "message": "Transaction not found."}

                    tx = data[0]
                    # Basic checks
                    if tx.get("transactionError"):
                        return {"success": False, "message": "Transaction failed on-chain."}

                    # Check native transfers
                    native_transfers = tx.get("nativeTransfers", [])
                    for transfer in native_transfers:
                        if transfer.get("toUserAccount") == WALLET_ADDRESS:
                            amount_sol = transfer.get("amount", 0) / 1_000_000_000
                            if abs(amount_sol - expected_amount) < 0.001:  # allow small difference
                                return {"success": True, "message": "Payment verified successfully."}

                    return {"success": False, "message": "Amount or destination wallet does not match."}

        except Exception as e:
            logger.error(f"Helius verification error: {e}")
            return {"success": False, "message": "Verification service temporarily unavailable."}

    # Fallback: Public RPC (less accurate but works)
    try:
        rpc_url = "https://api.mainnet-beta.solana.com"
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "getTransaction",
            "params": [
                tx_hash,
                {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}
            ]
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(rpc_url, json=payload, timeout=15) as resp:
                data = await resp.json()
                result = data.get("result")

                if not result:
                    return {"success": False, "message": "Transaction not found or not confirmed yet."}

                if result.get("meta", {}).get("err"):
                    return {"success": False, "message": "Transaction failed."}

                # Very basic check - in production Helius is strongly recommended
                return {"success": True, "message": "Transaction found (basic check). Please verify manually if needed."}

    except Exception as e:
        logger.error(f"RPC verification error: {e}")
        return {"success": False, "message": "Could not verify transaction. Try again later."}
