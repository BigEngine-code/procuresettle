# Local development

Run commands from the repository root with Bash, Git, Make, Python 3 and
rustup. [rust-toolchain.toml](../rust-toolchain.toml) selects Rust 1.95.0
and the `wasm32v1-none` target. While online, install the tools and cache
the locked dependencies for offline work.

```sh
rustup toolchain install 1.95.0 --profile minimal --component rustfmt --component clippy --target wasm32v1-none
cargo fetch --locked
```

## Daily checks

No running ledger is required. Pick a [Makefile](../Makefile) target while
editing, then run `make check` for all four checks in the first group.

| Command | What it checks |
| --- | --- |
| `make fmt` | Rust formatting without changing files |
| `make lint` | Clippy across all workspace targets with warnings denied |
| `make test` | Rust unit tests via `cargo test --workspace --locked` |
| `make check-evidence` | Checksums of committed evidence bundles |

Run these separately for Python tests and tracked file formatting.

```sh
python3 -m unittest discover -s tests -v  # make python-test
bash scripts/check-formatting.sh         # make check-formatting
```

## Before opening a PR

Use the [CI workflow](../.github/workflows/ci.yml) as the reference. Install
cargo-deny 0.22.1 and Stellar CLI 28.1.0 before going offline for the license
and contract checks.

- [ ] Run `make check` and both separate checks above.
- [ ] Check repository hygiene, licenses, private Rust documentation and Python syntax.

  ```sh
  bash scripts/check-repo-hygiene.sh
  cargo deny check licenses
  RUSTDOCFLAGS="-D warnings" cargo doc --workspace --no-deps --document-private-items --locked
  python3 -m py_compile scripts/*.py
  ```

- [ ] Build the contract, check its size and confirm tests and builds left snapshots and the lockfile unchanged.

  ```sh
  make build
  python3 scripts/check-wasm-size.py
  git diff --exit-code contracts/po-settlement/test_snapshots/ Cargo.lock
  ```

- [ ] Review the hosted proof dry runs and the live flagship and cancellation
  results on GitHub. The live proofs use Docker and a [Quickstart ledger](QUICKSTART.md).
