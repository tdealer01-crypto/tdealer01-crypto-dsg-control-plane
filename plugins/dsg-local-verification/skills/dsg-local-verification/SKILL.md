---
name: dsg-local-verification
description: Model and check local protocol invariants with the installed DSG standalone verifier. Report only observed results.
---
# Local verification
Read the actual specification and code. Identify assumptions and the property independently; never silently assume the desired conclusion. Create a dsg.invariants.v1 JSON model using the toolkit README and examples. Obtain reviewer agreement on the model's scope. If the CLI is not installed, review the plugin's bundled Python package and install it into a project virtual environment as described in the README. Run dsg-verify check MODEL --output evidence.json --git-root . in the project checkout. Report exit 0 PASS (model only), 1 FAIL (counterexample), 2 BLOCK (missing solver, inconsistent assumptions or unknown). Never claim implementation safety from an abstract model. Use dsg-verify integrity evidence.json for hash consistency only; rerun the model for verification. No remote MCP or production credentials are required. Do not publish or merge automatically. If tooling is missing, report NOT RUN and the missing dependency.
