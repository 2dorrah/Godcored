#!/usr/bin/env python3
"""
Bitcoin Core local-RPC automation.

Endpoint:
    http://127.0.0.1:8332

This program:
  1. Connects to local Bitcoin Core.
  2. Reads blockchain status.
  3. Requests a SegWit block template.
  4. Prints template information.
  5. Optionally submits a block supplied by the user/script.

It does NOT fabricate a Bitcoin block or private keys.
AUTOSUBMIT defaults to false.
"""

import base64
import json
import os
import time
import urllib.request
import urllib.error

RPC_URL = "http://127.0.0.1:8332"
RPC_USER = os.environ.get("BITCOIND_RPC_USER", "")
RPC_PASSWORD = os.environ.get("BITCOIND_RPC_PASSWORD", "")

AUTOSUBMIT = os.environ.get(
    "AUTOSUBMIT", "false"
).lower() in {"1", "true", "yes", "on"}

INTERVAL = int(os.environ.get("BLOCK_INTERVAL", "10"))


def bitcoin_rpc(method, params=None):
    payload = json.dumps({
        "jsonrpc": "1.0",
        "id": "python-automation",
        "method": method,
        "params": params or [],
    }).encode("utf-8")

    request = urllib.request.Request(
        RPC_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
    )

    if RPC_USER or RPC_PASSWORD:
        credentials = base64.b64encode(
            f"{RPC_USER}:{RPC_PASSWORD}".encode()
        ).decode()
        request.add_header(
            "Authorization",
            f"Basic {credentials}",
        )

    try:
        with urllib.request.urlopen(
            request,
            timeout=30,
        ) as response:
            result = json.loads(
                response.read().decode("utf-8")
            )
    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"Bitcoin Core RPC connection failed: {exc}"
        ) from exc

    if result.get("error") is not None:
        raise RuntimeError(
            f"Bitcoin Core RPC error: {result['error']}"
        )

    return result["result"]


def get_status():
    info = bitcoin_rpc("getblockchaininfo")

    print("=" * 64)
    print("BITCOIN CORE PYTHON AUTOMATION")
    print("=" * 64)
    print(f"RPC       : {RPC_URL}")
    print(f"Chain     : {info.get('chain')}")
    print(f"Blocks    : {info.get('blocks')}")
    print(f"Headers   : {info.get('headers')}")
    print(f"IBD       : {info.get('initialblockdownload')}")
    print(f"Best hash : {info.get('bestblockhash')}")
    print("=" * 64)

    return info


def get_template():
    template = bitcoin_rpc(
        "getblocktemplate",
        [{"rules": ["segwit"]}],
    )

    print(
        f"[TEMPLATE] height={template['height']} "
        f"tx={len(template.get('transactions', []))}"
    )

    print(
        f"[TEMPLATE] previous={template['previousblockhash']}"
    )

    print(
        f"[TEMPLATE] bits={template['bits']} "
        f"target={template['target']}"
    )

    return template


def submit_block(block_hex):
    """
    Submit already-serialized Bitcoin block hex through
    Bitcoin Core's submitblock RPC.

    Bitcoin Core returns None for an accepted block.
    """
    if not block_hex:
        raise ValueError("block_hex is empty")

    result = bitcoin_rpc(
        "submitblock",
        [block_hex],
    )

    if result is None:
        print("[SUBMITBLOCK] accepted")
    else:
        print(f"[SUBMITBLOCK] result={result}")

    return result


def automation_cycle():
    info = get_status()

    if info.get("initialblockdownload"):
        print("[WAIT] Bitcoin Core is still in initial block download.")
        return

    template = get_template()

    # Important: getblocktemplate supplies the data needed to
    # construct a valid candidate block. This script deliberately
    # does not invent transaction data or proof-of-work.
    print(
        "[READY] Bitcoin Core supplied a block template."
    )

    if AUTOSUBMIT:
        print(
            "[INFO] AUTOSUBMIT is enabled, but no candidate "
            "block is supplied by this cycle."
        )
    else:
        print(
            "[DRY-RUN] AUTOSUBMIT=false; nothing submitted."
        )

    return template


def main():
    print(
        "Starting local Bitcoin Core automation..."
    )

    while True:
        try:
            automation_cycle()
        except KeyboardInterrupt:
            print("\nStopped.")
            break
        except Exception as exc:
            print(f"[ERROR] {exc}")

        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
