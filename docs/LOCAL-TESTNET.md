# Local standalone Soroban testnet

Use a local standalone Stellar network to test ProcureSettle without touching
public Testnet or Mainnet. The network runs in Docker with the
`stellar/quickstart` image, serves Horizon, Soroban RPC, and Friendbot on port
`8000`, and uses the standalone network passphrase
`Standalone Network ; February 2017`.

This guide matches the protocol-28 setup used by the `flagship` job in
[`.github/workflows/ci.yml`](../.github/workflows/ci.yml). For a shorter setup
that runs the repository proof scripts, see [`docs/QUICKSTART.md`](QUICKSTART.md).
For a full contract walkthrough, see
[`docs/CLI-WALKTHROUGH.md`](CLI-WALKTHROUGH.md).

## Prerequisites

- Docker with a running daemon and free host port `8000`.
- Stellar CLI `28.1.0`.
- Rust `1.95.0` with the `wasm32v1-none` target.
- `curl` and `jq` for readiness checks and Friendbot funding.

Run commands from the repository root in one Bash shell. Use a private CLI
config directory so local signing keys do not mix with public identities:

```sh
export STELLAR_CONFIG_DIR="$PWD/.stellar-local"
mkdir -p "$STELLAR_CONFIG_DIR"
```

## Start the local network

The project pins this Quickstart digest for reproducible local proofs:

```sh
export QUICKSTART_IMAGE_DIGEST=sha256:4f8dfd693deba57fddef7f0bc722e4782c2e606c8675e3adc5438cebae249295
export QUICKSTART_IMAGE_TAG=procuresettle-proof-4f8dfd693deb

docker pull "stellar/quickstart@$QUICKSTART_IMAGE_DIGEST"
docker tag "stellar/quickstart@$QUICKSTART_IMAGE_DIGEST" \
  "stellar/quickstart:$QUICKSTART_IMAGE_TAG"
```

Start a fresh protocol-28 local standalone node with Docker:

```sh
docker rm -f procuresettle-local >/dev/null 2>&1 || true

docker run -d \
  --name procuresettle-local \
  --cpus 2 --memory 4g \
  -p 8000:8000 \
  "stellar/quickstart:$QUICKSTART_IMAGE_TAG" \
  --local \
  --protocol-version 28
```

`--local` selects a standalone ledger, and `--protocol-version 28` matches the
contract's Soroban SDK `28.0.0` and the repository proofs. The container uses
the pinned image bytes above. Quickstart's default local resource limits match
Testnet; no extra `--limits` flag is needed.

As an alternative, Stellar CLI 28.1.0 can start the same pinned bytes through
its container wrapper (this is what CI runs):

```sh
stellar --config-dir "$STELLAR_CONFIG_DIR" container start local \
  --name procuresettle-local \
  --cpus 2 --memory 4g \
  --protocol-version 28 \
  --image-tag-override "$QUICKSTART_IMAGE_TAG"
```

Choose one startup method, not both. If port `8000` is already allocated, stop
the old container or see [`docs/TROUBLESHOOTING.md`](TROUBLESHOOTING.md).

## Endpoints and network passphrase

The Quickstart container exposes all local services through host port `8000`:

| Service | Local URL |
| --- | --- |
| Horizon API | `http://localhost:8000` |
| Soroban RPC | `http://localhost:8000/soroban/rpc` |
| Friendbot | `http://localhost:8000/friendbot?addr=<address>` |
| Health check | `http://localhost:8000/health` |

The pinned image and repository proof scripts use
`http://localhost:8000/soroban/rpc` for Soroban RPC. The Stellar CLI `local`
network configuration points to the same local services. If you use a different
Quickstart version, confirm its RPC path before setting the URL.

The local network passphrase is:

```text
Standalone Network ; February 2017
```

Use this exact value, including spaces and the semicolon. Do not use the public
Testnet passphrase (`Test SDF Network ; September 2015`) or Mainnet passphrase
for a local node: signatures made for a different passphrase fail
authorization.

### Verify readiness, protocol, and passphrase

```sh
until curl -fsS http://localhost:8000/health \
  | jq -e '.database_connected and .core_up and .core_synced' >/dev/null; do
  sleep 2
done

stellar --config-dir "$STELLAR_CONFIG_DIR" network use local
stellar --config-dir "$STELLAR_CONFIG_DIR" network info --network local
```

`network info` should report `Protocol Version: 28` and the passphrase
`Standalone Network ; February 2017`. Keep `--config-dir` on every `stellar`
command to use the isolated local identities and network selection.

### Configure the network and use network flags

Stellar CLI's `local` network works with `--network local` after
`network use local`. If you need an explicit named configuration, add one with
the RPC URL and passphrase:

```sh
stellar --config-dir "$STELLAR_CONFIG_DIR" network add procuresettle-local \
  --rpc-url "http://localhost:8000/soroban/rpc" \
  --network-passphrase "Standalone Network ; February 2017"

stellar --config-dir "$STELLAR_CONFIG_DIR" network use procuresettle-local
```

For commands that should not depend on saved network preferences, pass the RPC
URL and passphrase directly:

```sh
stellar --config-dir "$STELLAR_CONFIG_DIR" contract invoke \
  --rpc-url "http://localhost:8000/soroban/rpc" \
  --network-passphrase "Standalone Network ; February 2017" \
  --contract-id "$CONTRACT_ID" \
  -- get_po --po_id 1
```

The repository proof scripts hard-code `--network local` when they call
Stellar CLI, so use `stellar network use local` (or keep the CLI `local` entry
pointing at this node) when running them. The Python proof harness talks to the
RPC endpoint `http://localhost:8000/soroban/rpc` directly.

## Fund test accounts with Friendbot

Generate disposable local identities, then fund each account from the local
Friendbot. The account is not on the ledger until Friendbot succeeds and
Horizon returns it:

```sh
for identity in issuer buyer supplier; do
  stellar --config-dir "$STELLAR_CONFIG_DIR" keys generate "$identity"
  address=$(stellar --config-dir "$STELLAR_CONFIG_DIR" keys public-key "$identity")

  for attempt in $(seq 1 30); do
    curl -sS --output /dev/null "http://localhost:8000/friendbot?addr=$address" || true
    if curl -fsS "http://localhost:8000/accounts/$address" >/dev/null 2>&1; then
      break
    fi
    sleep 2
  done

  curl -fsS "http://localhost:8000/accounts/$address" >/dev/null
  printf '%s: %s\n' "$identity" "$address"
done
```

Local Friendbot can return a transient HTTP 502 while the ledger starts, so
the loop retries and confirms the account through Horizon. You can also ask the
Stellar CLI to request funding:

```sh
stellar --config-dir "$STELLAR_CONFIG_DIR" keys fund buyer --network local
```

Fund only local `G...` addresses generated in this config directory. Never
send local Friendbot requests to a public network endpoint.

## Build and exercise ProcureSettle

Build the contract and use `--network local` (or the explicit URL and
passphrase flags above) for deployment and calls:

```sh
cargo test --workspace --locked
stellar contract build --locked --package procuresettle
```

To deploy the contract, create a test asset, and run a purchase-order
lifecycle, follow the commands in
[`docs/CLI-WALKTHROUGH.md`](CLI-WALKTHROUGH.md). For the protocol-28 flagship
and cancellation proofs, follow [`docs/PROOFS.md`](PROOFS.md); both use a fresh
local ledger and the same port `8000`.

## Stop and reset the local network

Stop and remove the container when you are done:

```sh
# For the Docker command above:
docker rm -f procuresettle-local

# For the Stellar CLI container wrapper:
stellar --config-dir "$STELLAR_CONFIG_DIR" container stop procuresettle-local
```

The config directory contains local signing keys. Keep it private and do not
commit it. A fresh container starts with an empty standalone ledger.
