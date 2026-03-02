from __future__ import annotations

import base64

from algosdk import mnemonic
from algosdk.atomic_transaction_composer import AccountTransactionSigner
from algosdk.logic import get_application_address
from algosdk import transaction
from algosdk.transaction import ApplicationCreateTxn, StateSchema
from algosdk.v2client import algod

TOKEN = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
ALGOD_URL = "http://localhost:4001"


APPROVAL_TEAL = """
#pragma version 8
int 1
return
""".strip()

CLEAR_TEAL = """
#pragma version 8
int 1
return
""".strip()


def compile_program(client: algod.AlgodClient, source: str) -> bytes:
    compiled = client.compile(source)
    return base64.b64decode(compiled["result"])


def main() -> None:
    admin_mnemonic = input("Paste ALGO_ADMIN_MNEMONIC: ").strip()
    if not admin_mnemonic:
        raise RuntimeError("missing_mnemonic")

    private_key = mnemonic.to_private_key(admin_mnemonic)
    sender = mnemonic.to_public_key(admin_mnemonic)

    client = algod.AlgodClient(TOKEN, ALGOD_URL)
    params = client.suggested_params()

    approval_program = compile_program(client, APPROVAL_TEAL)
    clear_program = compile_program(client, CLEAR_TEAL)

    txn = ApplicationCreateTxn(
        sender=sender,
        sp=params,
        on_complete=0,
        approval_program=approval_program,
        clear_program=clear_program,
        global_schema=StateSchema(num_uints=0, num_byte_slices=0),
        local_schema=StateSchema(num_uints=0, num_byte_slices=0),
    )

    signer = AccountTransactionSigner(private_key)
    signed = signer.sign_transaction(txn)
    txid = client.send_transaction(signed)
    result = transaction.wait_for_confirmation(client, txid, 8)

    app_id = result.get("application-index")
    if not app_id:
        raise RuntimeError("app_deploy_failed")

    app_address = get_application_address(app_id)

    print(f"ALGO_APP_ID={app_id}")
    print(f"ALGO_APP_ADDRESS={app_address}")
    print(f"DEPLOY_TX_ID={txid}")


if __name__ == "__main__":
    main()
