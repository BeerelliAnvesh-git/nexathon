from algosdk.kmd import KMDClient
from algosdk import mnemonic

def get_localnet_mnemonic():
    # Connect to the KMD port forwarded from GitHub Codespaces
    kmd = KMDClient("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "http://localhost:4002")
    
    # 1. Find the pre-funded LocalNet wallet
    wallets = kmd.list_wallets()
    wallet_id = next(w['id'] for w in wallets if w['name'] == 'unencrypted-default-wallet')
    
    # 2. Unlock it (default password is blank)
    handle = kmd.init_wallet_handle(wallet_id, "")
    
    # 3. Grab the master address
    whale_addr = kmd.list_keys(handle)[0]
    
    # 4. Extract the private key and convert to the real 25 words
    priv_key = kmd.export_key(handle, "", whale_addr)
    return mnemonic.from_private_key(priv_key)

print("\n--- YOUR REAL LOCALNET WHALE MNEMONIC ---")
print(f'ALGO_ADMIN_MNEMONIC="{get_localnet_mnemonic()}"\n')