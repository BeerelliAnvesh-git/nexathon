from __future__ import annotations

from algosdk import mnemonic
from algosdk.kmd import KMDClient
from algosdk.v2client import algod

TOKEN = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
KMD_URL = "http://localhost:4002"
ALGOD_URL = "http://localhost:4001"
WALLET_NAME = "unencrypted-default-wallet"


def main() -> None:
    kmd = KMDClient(TOKEN, KMD_URL)
    wallets = kmd.list_wallets()
    wallet = next((item for item in wallets if item.get("name") == WALLET_NAME), None)
    if wallet is None:
        raise RuntimeError(f"wallet_not_found: {WALLET_NAME}")

    handle = kmd.init_wallet_handle(wallet["id"], "")
    try:
        keys = kmd.list_keys(handle)
        if not keys:
            raise RuntimeError("wallet_has_no_keys")
        address = keys[0]
        private_key = kmd.export_key(handle, "", address)
    finally:
        try:
            kmd.release_wallet_handle(handle)
        except Exception:
            pass

    phrase = mnemonic.from_private_key(private_key)

    algod_client = algod.AlgodClient(TOKEN, ALGOD_URL)
    balance = int(algod_client.account_info(address).get("amount", 0))

    print(f"ALGO_ADMIN_ADDRESS={address}")
    print(f"ALGO_ADMIN_BALANCE={balance}")
    print(f"ALGO_ADMIN_MNEMONIC={phrase}")


if __name__ == "__main__":
    main()
