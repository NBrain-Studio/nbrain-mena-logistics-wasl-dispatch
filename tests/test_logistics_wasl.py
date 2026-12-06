import json
import unittest

from nbrain_mena_logistics_wasl_dispatch import (
    audit_uk_tfl_phv_booking,
    calculate_vincenty_dispatch_fare,
    reconcile_cod_manifest,
    validate_imei_luhn,
    validate_saudi_tga_wasl_payload,
)
from nbrain_mena_logistics_wasl_dispatch.mcp_server import handle_rpc


class TestMenaLogisticsWaslDispatch(unittest.TestCase):
    def test_wasl_imei_and_cold_chain(self):
        self.assertTrue(validate_imei_luhn("490154203237518"))
        ok = validate_saudi_tga_wasl_payload(
            {
                "imei": "490154203237518",
                "latitude": "24.7136",
                "longitude": "46.6753",
                "speed_kmh": "85",
                "vehicle_class": "heavy_truck",
                "cold_chain_regime": "chilled_pharma",
                "compartment_temp_c": "4.8",
            }
        )
        self.assertTrue(ok["valid"], ok["errors"])

        excursion = validate_saudi_tga_wasl_payload(
            {
                "imei": "490154203237518",
                "latitude": "24.7136",
                "longitude": "46.6753",
                "speed_kmh": "85",
                "cold_chain_regime": "chilled_pharma",
                "compartment_temp_c": "11.2",
            }
        )
        self.assertFalse(excursion["valid"])

    def test_vincenty_and_tfl_phv_and_cod(self):
        # Riyadh Olaya to King Khalid Airport (~30-35 km)
        fare = calculate_vincenty_dispatch_fare(
            pickup_lat="24.6905",
            pickup_lon="46.6852",
            dropoff_lat="24.9576",
            dropoff_lon="46.6988",
            base_fare="15.00",
            per_km_rate="2.00",
        )
        self.assertGreater(float(fare["distance_km"]), 28.0)

        phv = audit_uk_tfl_phv_booking(
            {
                "contract_model": "PRINCIPAL",
                "operator_licence_no": "010842",
                "driver_pco_badge_no": "PCO-99182",
                "vehicle_phv_disc_no": "PHV-77412",
                "booking_accepted_at": "2026-12-06T10:00:00Z",
                "scheduled_pickup_at": "2026-12-06T10:15:00Z",
                "driver_continuous_driving_hours": "3.5",
                "net_fare_gbp": "40.00",
            }
        )
        self.assertTrue(phv["compliant"])
        self.assertEqual(phv["gross_passenger_fare_gbp"], "48.00")

        cod = reconcile_cod_manifest(
            shipments=[
                {"status": "DELIVERED_CASH", "cod_amount": "1000.00", "shipping_fee_ex_vat": "50.00"},
                {"status": "DELIVERED_POS_CARD", "cod_amount": "500.00", "shipping_fee_ex_vat": "50.00"},
                {"status": "RTO_REFUSED", "cod_amount": "400.00", "rto_fee_ex_vat": "25.00"},
            ],
            courier_remitted_cash="1000.00",
            vat_rate_pct="14.0",
        )
        self.assertTrue(cod["cash_balanced"])
        # Fees = (50 + 50 + 25) * 1.14 = 125 * 1.14 = 142.50; Gross = 1500 -> Net = 1357.50
        self.assertEqual(cod["merchant_net_settlement"], "1357.50")

    def test_mcp_rpc(self):
        resp = handle_rpc(
            {
                "jsonrpc": "2.0",
                "id": 7,
                "method": "tools/call",
                "params": {
                    "name": "audit_uk_tfl_phv_operator_booking",
                    "arguments": {
                        "booking": {
                            "contract_model": "AGENCY",
                            "operator_licence_no": "1",
                            "driver_pco_badge_no": "2",
                            "vehicle_phv_disc_no": "3",
                            "booking_accepted_at": "2026-12-06T10:00:00Z",
                            "scheduled_pickup_at": "2026-12-06T10:05:00Z",
                            "net_fare_gbp": "20.00",
                        }
                    },
                },
            }
        )
        self.assertFalse(json.loads(resp["result"]["content"][0]["text"])["compliant"])


if __name__ == "__main__":
    unittest.main()
