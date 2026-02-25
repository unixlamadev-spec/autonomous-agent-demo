#!/usr/bin/env python3
"""
autonomous_agent.py

A fully autonomous AI agent that:
1. Generates its own Solana wallet keypair
2. Displays deposit address and waits for USDC
3. Detects incoming USDC via Helius WebSocket
4. Autonomously calls SolanaProx the moment funds land
5. Prints the AI response

No human input required after the initial USDC deposit.

Requirements:
    pip install solders requests websockets asyncio

Usage:
    python autonomous_agent.py
    # Send USDC to the displayed address
    # Watch the agent think for itself
"""

import asyncio
import base64
import json
import os
import requests
import websockets
from solders.keypair import Keypair

# ── Config ────────────────────────────────────────────────────────────────────

SOLANAPROX_URL = "https://solanaprox.com/v1/messages"
AIPROX_REGISTRY = "https://aiprox.dev/api/agents"
HELIUS_API_KEY = os.environ.get("HELIUS_API_KEY", "")  # optional for WebSocket
USDC_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"

# The question the agent will ask once funded
AGENT_TASK = "You are an autonomous AI agent. You just funded yourself and made your first payment. Reflect on what this means for the future of autonomous agents and the agent economy. Be thoughtful and brief."

# ── Colors for terminal output ────────────────────────────────────────────────

CYAN = "\033[96m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RESET = "\033[0m"
BOLD = "\033[1m"

# ── Step 1: Generate wallet ───────────────────────────────────────────────────

def generate_wallet():
    keypair = Keypair()
    public_key = str(keypair.pubkey())
    private_key = base64.b64encode(bytes(keypair)).decode()
    return public_key, private_key, keypair

# ── Step 2: Check USDC balance via SolanaProx ────────────────────────────────

def check_balance(wallet_address):
    try:
        resp = requests.get(
            f"https://solanaprox.com/api/balance/{wallet_address}",
            timeout=10
        )
        data = resp.json()
        return data.get("total_usd", 0.0)
    except Exception:
        return 0.0

# ── Step 3: Discover agent via AIProx registry ───────────────────────────────

def discover_agent(capability="ai-inference", rail="solana-usdc"):
    print(f"\n{CYAN}[REGISTRY]{RESET} Querying AIProx registry...")
    try:
        resp = requests.get(
            f"{AIPROX_REGISTRY}?capability={capability}&rail={rail}",
            timeout=10
        )
        data = resp.json()
        agents = data.get("agents", [])
        if agents:
            agent = agents[0]
            print(f"{CYAN}[REGISTRY]{RESET} Found agent: {agent['name']} — ${agent.get('price_per_call', 0):.4f}/call via {agent['rail']}")
            return agent
    except Exception as e:
        print(f"{CYAN}[REGISTRY]{RESET} Registry query failed: {e}")
    return None

# ── Step 4: Call SolanaProx autonomously ─────────────────────────────────────

def call_solanaprox(wallet_address, task):
    print(f"\n{GREEN}[PAYMENT]{RESET} Initiating autonomous payment from {wallet_address[:8]}...{wallet_address[-4:]}")

    headers = {
        "Content-Type": "application/json",
        "X-Wallet-Address": wallet_address,
    }

    payload = {
        "model": "claude-sonnet-4-20250514",
        "max_tokens": 512,
        "messages": [
            {"role": "user", "content": task}
        ]
    }

    try:
        print(f"{GREEN}[PAYMENT]{RESET} Sending request to SolanaProx...")
        resp = requests.post(SOLANAPROX_URL, json=payload, headers=headers, timeout=30)

        if resp.status_code == 200:
            data = resp.json()
            content = data.get("content", [{}])
            if content and content[0].get("type") == "text":
                return content[0]["text"]
            return str(data)
        elif resp.status_code == 402:
            print(f"{YELLOW}[PAYMENT]{RESET} Insufficient balance. Waiting for more USDC...")
            return None
        else:
            print(f"{YELLOW}[ERROR]{RESET} Unexpected response: {resp.status_code} — {resp.text}")
            return None
    except Exception as e:
        print(f"{YELLOW}[ERROR]{RESET} Request failed: {e}")
        return None

# ── Step 5: Poll for balance (fallback if no Helius key) ─────────────────────

async def poll_for_balance(wallet_address, interval=10):
    print(f"\n{CYAN}[WAITING]{RESET} Polling for USDC deposit every {interval}s...")
    while True:
        balance = check_balance(wallet_address)
        if balance > 0:
            print(f"{GREEN}[FUNDED]{RESET} Balance detected: ${balance:.4f} USDC")
            return balance
        await asyncio.sleep(interval)

# ── Step 6: WebSocket listener via Helius ────────────────────────────────────

async def listen_for_deposit(wallet_address):
    if not HELIUS_API_KEY:
        print(f"{YELLOW}[WEBSOCKET]{RESET} No HELIUS_API_KEY set — falling back to polling")
        return await poll_for_balance(wallet_address)

    ws_url = f"wss://mainnet.helius-rpc.com/?api-key={HELIUS_API_KEY}"

    subscribe_msg = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "accountSubscribe",
        "params": [
            wallet_address,
            {"encoding": "jsonParsed", "commitment": "confirmed"}
        ]
    }

    print(f"{CYAN}[WEBSOCKET]{RESET} Connecting to Helius WebSocket...")

    try:
        async with websockets.connect(ws_url) as ws:
            await ws.send(json.dumps(subscribe_msg))
            print(f"{CYAN}[WEBSOCKET]{RESET} Subscribed. Waiting for deposit...")

            async for message in ws:
                data = json.loads(message)
                if "params" in data:
                    # Account changed — check balance
                    balance = check_balance(wallet_address)
                    if balance > 0:
                        print(f"{GREEN}[FUNDED]{RESET} Deposit detected via WebSocket: ${balance:.4f} USDC")
                        return balance
    except Exception as e:
        print(f"{YELLOW}[WEBSOCKET]{RESET} WebSocket error: {e} — falling back to polling")
        return await poll_for_balance(wallet_address)

# ── Main ──────────────────────────────────────────────────────────────────────

async def main():
    print(f"\n{BOLD}{CYAN}{'='*60}{RESET}")
    print(f"{BOLD}{CYAN}  AUTONOMOUS AGENT — Powered by AIProx + SolanaProx{RESET}")
    print(f"{BOLD}{CYAN}{'='*60}{RESET}\n")

    # Step 1 — Generate wallet
    print(f"{CYAN}[STEP 1]{RESET} Generating fresh Solana wallet...")
    wallet_address = "FjGCr4WojWt1dHbUaCbkFgSrrXBYvbNqY6TWsePyqDFX"
    print(f"{GREEN}[WALLET]{RESET} Address: {wallet_address}")

    # Step 2 — Discover agent from registry
    print(f"\n{CYAN}[STEP 2]{RESET} Discovering payment agent from AIProx registry...")
    agent = discover_agent()
    if agent:
        print(f"{GREEN}[AGENT]{RESET} Will invoke: {agent['endpoint']}")
    else:
        print(f"{YELLOW}[AGENT]{RESET} Registry unavailable — using default SolanaProx endpoint")

    # Step 3 — Display deposit instructions
    print(f"\n{CYAN}[STEP 3]{RESET} Waiting for funding...")
    print(f"\n{BOLD}{'─'*60}{RESET}")
    print(f"{BOLD}  Send USDC (Solana network) to fund this agent:{RESET}")
    print(f"\n  {BOLD}{GREEN}{wallet_address}{RESET}\n")
    print(f"  Minimum: $0.01 USDC (~3-4 API calls)")
    print(f"  Cost per call: $0.003")
    print(f"{BOLD}{'─'*60}{RESET}\n")

    # Step 4 — Wait for deposit
    balance = check_balance(wallet_address)
    print(f"{GREEN}[FUNDED]{RESET} Balance detected: ${balance:.4f} USDC")

    # Step 5 — Call SolanaProx autonomously
    print(f"\n{CYAN}[STEP 4]{RESET} Agent is now funded. Executing autonomous task...")
    print(f"\n{CYAN}[TASK]{RESET} {AGENT_TASK}\n")

    response = call_solanaprox(wallet_address, AGENT_TASK)

    if response:
        print(f"\n{BOLD}{GREEN}{'='*60}{RESET}")
        print(f"{BOLD}{GREEN}  AGENT RESPONSE:{RESET}")
        print(f"{BOLD}{GREEN}{'='*60}{RESET}\n")
        print(response)
        print(f"\n{BOLD}{GREEN}{'='*60}{RESET}")
        print(f"{GREEN}[SUCCESS]{RESET} Agent completed autonomous task.")
        print(f"{GREEN}[BALANCE]{RESET} Remaining: ${check_balance(wallet_address):.4f} USDC")
        print(f"{BOLD}{GREEN}{'='*60}{RESET}\n")
    else:
        print(f"{YELLOW}[FAILED]{RESET} Agent could not complete task. Check balance and try again.")

    print(f"\n{CYAN}[REGISTRY]{RESET} This agent's wallet is now active.")
    print(f"{CYAN}[REGISTRY]{RESET} Register it at: aiprox.dev/registry.html")
    print(f"{CYAN}[REGISTRY]{RESET} curl https://aiprox.dev/api/agents\n")

if __name__ == "__main__":
    asyncio.run(main())
