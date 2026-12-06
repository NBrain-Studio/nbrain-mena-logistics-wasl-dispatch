# AGENTS.md — `nbrain-mena-logistics-wasl-dispatch`

## Purpose
Saudi TGA Wasl cold-chain, UK TfL PHV compliance, WGS84 Vincenty & last-mile COD ledger MCP

## Architecture & Invariants
- Package root: `src/nbrain_mena_logistics_wasl_dispatch/` (pure Python 3.10+ stdlib, zero external dependencies).
- MCP Server: `python -m nbrain_mena_logistics_wasl_dispatch.mcp_server` (JSON-RPC 2.0 over `stdio`).
- Exposed MCP Tools:
- `validate_saudi_tga_wasl_telemetry`
- `calculate_wgs84_vincenty_dispatch_fare`
- `audit_uk_tfl_phv_operator_booking`
- `reconcile_last_mile_cod_manifest`

## Verification Command
```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```
