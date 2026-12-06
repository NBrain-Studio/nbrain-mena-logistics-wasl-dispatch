"""JSON-RPC 2.0 stdio MCP server for nbrain-mena-logistics-wasl-dispatch."""
from __future__ import annotations

import json
import sys
from typing import Any

from .engine import (
    audit_uk_tfl_phv_booking,
    calculate_vincenty_dispatch_fare,
    reconcile_cod_manifest,
    validate_saudi_tga_wasl_payload,
)

TOOLS = [
    {
        "name": "validate_saudi_tga_wasl_telemetry",
        "description": "Validate Saudi TGA Wasl commercial fleet GPS/IMEI Luhn telemetry and SFDA cold-chain temperature bounds.",
        "inputSchema": {
            "type": "object",
            "properties": {"payload": {"type": "object"}},
            "required": ["payload"],
        },
    },
    {
        "name": "calculate_wgs84_vincenty_dispatch_fare",
        "description": "Compute 0.5mm-precision WGS84 Vincenty ellipsoidal distance and exact-Decimal ride/delivery dispatch fare.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "pickup_lat": {"type": "string"},
                "pickup_lon": {"type": "string"},
                "dropoff_lat": {"type": "string"},
                "dropoff_lon": {"type": "string"},
                "base_fare": {"type": "string"},
                "per_km_rate": {"type": "string"},
                "surge_multiplier": {"type": "string"},
                "vat_rate_pct": {"type": "string"},
            },
            "required": ["pickup_lat", "pickup_lon", "dropoff_lat", "dropoff_lon"],
        },
    },
    {
        "name": "audit_uk_tfl_phv_operator_booking",
        "description": "Audit a London TfL Private Hire (PHV) booking for Principal-contract 20% VAT compliance, pre-booking timestamps, and driver rest hours.",
        "inputSchema": {
            "type": "object",
            "properties": {"booking": {"type": "object"}},
            "required": ["booking"],
        },
    },
    {
        "name": "reconcile_last_mile_cod_manifest",
        "description": "Reconcile a courier's Cash-on-Delivery (COD) & Return-to-Origin (RTO) manifest and compute merchant net settlement.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "shipments": {"type": "array", "items": {"type": "object"}},
                "courier_remitted_cash": {"type": "string"},
                "vat_rate_pct": {"type": "string"},
            },
            "required": ["shipments", "courier_remitted_cash"],
        },
    },
]


def handle_rpc(req: dict[str, Any]) -> dict[str, Any] | None:
    method = req.get("method")
    req_id = req.get("id")
    if method == "notifications/initialized":
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "nbrain-mena-logistics-wasl-dispatch", "version": "1.0.0"},
            },
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = req.get("params", {})
        name = params.get("name")
        args = params.get("arguments", {})
        try:
            if name == "validate_saudi_tga_wasl_telemetry":
                out = validate_saudi_tga_wasl_payload(args["payload"])
            elif name == "calculate_wgs84_vincenty_dispatch_fare":
                out = calculate_vincenty_dispatch_fare(**args)
            elif name == "audit_uk_tfl_phv_operator_booking":
                out = audit_uk_tfl_phv_booking(args["booking"])
            elif name == "reconcile_last_mile_cod_manifest":
                out = reconcile_cod_manifest(**args)
            else:
                raise ValueError(f"Unknown tool: {name}")
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}]},
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "isError": True,
                    "content": [{"type": "text", "text": json.dumps({"error": str(exc)})}],
                },
            }
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] in ("--version", "-v"):
        print("nbrain-mena-logistics-wasl-dispatch 1.0.0")
        return
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        resp = handle_rpc(json.loads(line))
        if resp is not None:
            print(json.dumps(resp, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
