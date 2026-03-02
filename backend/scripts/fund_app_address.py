from __future__ import annotations

from algosdk import mnemonic
from algosdk.atomic_transaction_composer import AccountTransactionSigner
from algosdk.logic import get_application_address
from algosdk import transaction
from algosdk.transaction import PaymentTxn
from algosdk.v2client import algod

TOKEN = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
ALGOD_URL = "http://localhost:4001"


def main() -> None:
    admin_mnemonic = input("Paste ALGO_ADMIN_MNEMONIC: ").strip()
    app_id_raw = input("Paste ALGO_APP_ID: ").strip()
    amount_raw = input("Funding amount in microAlgos [default 3000000]: ").strip() or "3000000"

    app_id = int(app_id_raw)
    amount = int(amount_raw)

    private_key = mnemonic.to_private_key(admin_mnemonic)
    sender = mnemonic.to_public_key(admin_mnemonic)
    receiver = get_application_address(app_id)

    client = algod.AlgodClient(TOKEN, ALGOD_URL)
    params = client.suggested_params()

    txn = PaymentTxn(sender=sender, sp=params, receiver=receiver, amt=amount)
    signer = AccountTransactionSigner(private_key)
    signed = signer.sign_transaction(txn)
    txid = client.send_transaction(signed)
    transaction.wait_for_confirmation(client, txid, 8)

    balance = int(client.account_info(receiver).get("amount", 0))

    print(f"APP_ADDRESS={receiver}")
    print(f"APP_BALANCE={balance}")
    print(f"FUND_TX_ID={txid}")


if __name__ == "__main__":
    main()
