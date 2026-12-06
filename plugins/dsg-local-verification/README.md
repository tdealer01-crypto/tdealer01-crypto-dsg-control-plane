# DSG Standalone Verifier — 0.1.0 candidate

Offline invariant checker for external projects. No DSG API, AWS account, OAuth, GitHub Actions or LLM is required to run the core. It uses the actual Z3 shared-library C API. This is new standalone code based on the DSG evidence-first pattern, not copied from the proprietary runtime. The repository's Apache-2.0 license applies to this package; Z3 is a separate dependency and is not bundled.

## Claude Code plugin

Add the existing public marketplace and install the seventh plugin:

    /plugin marketplace add tdealer01-crypto/tdealer01-crypto-dsg-control-plane
    /plugin install dsg-local-verification@dsg-plugins

These are the intended commands after the marketplace entry is merged. The plugin ships a skill and Python source, not an installed solver. Claude CLI installation has not yet been verified. No MCP or OAuth configuration is required for the local verifier.

## Run without an AI client

Clone or vendor the reviewed public source. From plugins/dsg-local-verification in the checkout, with Python 3.10+:

    python -m venv .venv
    . .venv/bin/activate
    python -m pip install '.[solver]'
    python -m unittest discover -s tests -v
    dsg-verify check examples/anti-amplification.json --output result.json
    dsg-verify integrity result.json

Alternatively, with a suitable system libz3 already installed, run python -m dsg_verify from this directory without installing the Python package. The pip solver dependency installation path and other platforms remain unverified; Linux with Python 3.13.5 and system Z3 4.13.3.0 was tested on the original candidate. If the solver is missing, the verifier reports BLOCK.

## Results

| Exit | Meaning |
|---|---|
| 0 | PASS: satisfiable assumptions and every negated property unsatisfiable in Z3. |
| 1 | FAIL: counterexample to at least one property. |
| 2 | BLOCK: invalid input, inconsistent assumptions, solver unknown or missing solver. |

The report records solver version, model hash, query hashes and counterexamples when available. --git-root . records checked-out commit and dirty status, not implementation equivalence. integrity checks the self-contained SHA-256 digest only; it is not a signature or independent authenticity proof. An attacker able to edit the report can recompute the digest. Rerun reviewed models with trusted tooling.

## Model contract

JSON object: schema (dsg.invariants.v1), variables (names mapped to Int or Bool), assumptions (Boolean expressions) and properties (named Boolean expressions). Prefix arrays express operators, for example ["<=", "sent", "received"]. Supported: Boolean and, or, not, =>; equality =, distinct; integer comparisons <, <=, >, >=; binary +, -; multiplication by an integer literal; typed ite. Strings refer only to declared variables. No arbitrary SMT input or code evaluation. Mathematical integers do not model machine overflow. No quantifiers, bitvectors, cryptographic proofs or automatic implementation extraction. Limits: 256 KiB JSON, 128 variables/assumptions, 32 properties, depth 32, 10,000 expression nodes, per-query timeout 1–10,000 ms. Run untrusted models in resource-limited isolation. A solver crash or resource exhaustion is never PASS.

## External CI

Vendor the reviewed package into tools/dsg-verifier in your project. Create a reviewed model at verification/protocol.json. Copy integrations/github/dsg-verification.yml to your repository workflow directory after reviewing and pinning third-party actions. This is an example, not an activated workflow or verified hosted CI run. It uses no DSG secrets and requests read-only contents permission. Protect the model and verifier with code-owner review. The project supplies its own compute. The byte-budget example is illustrative, not an implementation model of mesh.

## Evidence and limitations

Original candidate: 22/22 local regression tests passed again on 2026-12-06. The nine core/package/test/model Git blobs were read back and matched the tested local files byte-for-byte. Marketplace CLI install, external GitHub Actions, and AWS CI for the final PR commit have not been verified at preparation time. No claim of security certification, production readiness or cryptographic algorithm security is made. A protocol reviewer must verify the assumptions and implementation mapping before relying on a model PASS.
