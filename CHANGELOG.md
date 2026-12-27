# Changelog

## v1.0.0

Initial portfolio release of the Supply Chain AI Assistant for industrial spare parts inventory and replenishment.

### Added

- A responsive dashboard with sign-in, multilingual chat, report tracking and authenticated PDF preview and download.
- A versioned agent registry and an allowlist of MCP tools for inventory, sales, policy queries, stock analysis and report management.
- Amazon Bedrock Nova Lite inference and OpenSearch semantic policy retrieval. Python calculates replenishment quantities from validated SKU rules.
- Temporal workflows with parallel inventory and sales retrieval, activity retries, human approval or rejection, and a 24-hour decision window.
- PDF finalization and an idempotent local email outbox for approved reports.
- Role and warehouse access checks, database migrations, repeatable demo seeding and Docker Compose deployment.
- Automated checks for access control, calculations, workflow replay, report handling and browser behavior.

### Validation

The manual Docker walkthrough exercised live Nova Lite inference, MCP inventory retrieval, semantic policy retrieval, Temporal analysis, PDF generation, manager approval, PDF finalization and local outbox creation. The optional automated AWS integration tests were not run.

See the [validation notes](README.md#validation), [application screenshots](README.md#application-screenshots) and [known limitations](README.md#known-limitations).
