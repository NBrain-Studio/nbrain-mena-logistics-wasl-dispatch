"""Deterministic fleet telematics (TGA Wasl), TfL PHV compliance, WGS84 Vincenty & COD settlement."""
from __future__ import annotations

import datetime as dt
import math
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

COLD_CHAIN_BOUNDS_C: dict[str, tuple[Decimal, Decimal]] = {
    "chilled_pharma": (Decimal("2.0"), Decimal("8.0")),
    "frozen_cargo": (Decimal("-40.0"), Decimal("-18.0")),
    "controlled_ambient": (Decimal("15.0"), Decimal("25.0")),
}


def _dec(val: str | int | Decimal, name: str) -> Decimal:
    if isinstance(val, float):
        raise TypeError(f"{name} must be str, int, or Decimal (IEEE-754 float rejected)")
    try:
        return Decimal(str(val))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Invalid Decimal for {name}: {val!r}") from exc


def _q2(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def validate_imei_luhn(imei: str) -> bool:
    """Validate a 15-digit telematics tracker IMEI using ISO/IEC 7812 Luhn mod-10."""
    clean = imei.strip()
    if len(clean) != 15 or not clean.isdigit():
        return False
    total = 0
    for idx, ch in enumerate(clean):
        d = int(ch)
        if idx % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def validate_saudi_tga_wasl_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate a Saudi TGA Wasl telematics & SFDA cold-chain telemetry packet."""
    errors: list[str] = []
    warnings: list[str] = []

    imei = str(payload.get("imei", "")).strip()
    if not validate_imei_luhn(imei):
        errors.append("Invalid 15-digit telematics IMEI (failed Luhn check)")

    lat = _dec(payload.get("latitude", "0"), "latitude")
    lon = _dec(payload.get("longitude", "0"), "longitude")
    if not (Decimal("16.0") <= lat <= Decimal("32.5") and Decimal("34.4") <= lon <= Decimal("55.8")):
        errors.append(f"Coordinates ({lat}, {lon}) fall outside Kingdom of Saudi Arabia WASL geofence")

    vtype = str(payload.get("vehicle_class", "heavy_truck")).strip().lower()
    speed = _dec(payload.get("speed_kmh", "0"), "speed_kmh")
    max_speed = Decimal("100") if vtype == "heavy_truck" else Decimal("120")
    if speed < Decimal("0"):
        errors.append("speed_kmh cannot be negative")
    elif speed > max_speed:
        warnings.append(f"Speed {speed} km/h exceeds TGA {vtype} statutory limit ({max_speed} km/h)")

    regime = payload.get("cold_chain_regime")
    if regime is not None:
        reg_key = str(regime).strip().lower()
        if reg_key not in COLD_CHAIN_BOUNDS_C:
            errors.append(f"Unknown cold_chain_regime {regime!r}")
        else:
            temp = _dec(payload.get("compartment_temp_c", "999"), "compartment_temp_c")
            lo, hi = COLD_CHAIN_BOUNDS_C[reg_key]
            if not (lo <= temp <= hi):
                errors.append(
                    f"SFDA/WASL cold-chain excursion: {temp}C outside [{lo}C, {hi}C] for {reg_key}"
                )

    return {
        "valid": len(errors) == 0,
        "platform": "Saudi-TGA-Wasl",
        "errors": errors,
        "warnings": warnings,
    }


def vincenty_wgs84_distance_m(lat1_deg: float, lon1_deg: float, lat2_deg: float, lon2_deg: float) -> float:
    """Compute oblate-spheroid WGS84 geodesic distance in meters using Vincenty's inverse formula."""
    if abs(lat1_deg - lat2_deg) < 1e-12 and abs(lon1_deg - lon2_deg) < 1e-12:
        return 0.0

    a = 6378137.0
    f = 1.0 / 298.257223563
    b = (1.0 - f) * a

    phi1, phi2 = math.radians(lat1_deg), math.radians(lat2_deg)
    u1 = math.atan((1.0 - f) * math.tan(phi1))
    u2 = math.atan((1.0 - f) * math.tan(phi2))
    diff_lon = math.radians(lon2_deg - lon1_deg)

    sin_u1, cos_u1 = math.sin(u1), math.cos(u1)
    sin_u2, cos_u2 = math.sin(u2), math.cos(u2)

    lam = diff_lon
    for _ in range(200):
        sin_lam, cos_lam = math.sin(lam), math.cos(lam)
        sin_sigma = math.hypot(
            cos_u2 * sin_lam,
            cos_u1 * sin_u2 - sin_u1 * cos_u2 * cos_lam,
        )
        if sin_sigma == 0.0:
            return 0.0
        cos_sigma = sin_u1 * sin_u2 + cos_u1 * cos_u2 * cos_lam
        sigma = math.atan2(sin_sigma, cos_sigma)
        sin_alpha = cos_u1 * cos_u2 * sin_lam / sin_sigma
        cos_sq_alpha = 1.0 - sin_alpha * sin_alpha
        cos_2sigma_m = cos_sigma - 2.0 * sin_u1 * sin_u2 / cos_sq_alpha if cos_sq_alpha != 0.0 else 0.0
        c = (f / 16.0) * cos_sq_alpha * (4.0 + f * (4.0 - 3.0 * cos_sq_alpha))
        lam_prev = lam
        lam = diff_lon + (1.0 - c) * f * sin_alpha * (
            sigma + c * sin_sigma * (cos_2sigma_m + c * cos_sigma * (-1.0 + 2.0 * cos_2sigma_m * cos_2sigma_m))
        )
        if abs(lam - lam_prev) < 1e-12:
            break

    u_sq = cos_sq_alpha * (a * a - b * b) / (b * b)
    big_a = 1.0 + (u_sq / 16384.0) * (4096.0 + u_sq * (-768.0 + u_sq * (320.0 - 175.0 * u_sq)))
    big_b = (u_sq / 1024.0) * (256.0 + u_sq * (-128.0 + u_sq * (74.0 - 47.0 * u_sq)))
    delta_sigma = (
        big_b
        * sin_sigma
        * (
            cos_2sigma_m
            + (big_b / 4.0)
            * (
                cos_sigma * (-1.0 + 2.0 * cos_2sigma_m * cos_2sigma_m)
                - (big_b / 6.0) * cos_2sigma_m * (-3.0 + 4.0 * sin_sigma * sin_sigma) * (-3.0 + 4.0 * cos_2sigma_m * cos_2sigma_m)
            )
        )
    )
    return b * big_a * (sigma - delta_sigma)


def calculate_vincenty_dispatch_fare(
    *,
    pickup_lat: str | Decimal,
    pickup_lon: str | Decimal,
    dropoff_lat: str | Decimal,
    dropoff_lon: str | Decimal,
    base_fare: str | int | Decimal = "12.00",
    per_km_rate: str | int | Decimal = "2.50",
    surge_multiplier: str | int | Decimal = "1.00",
    vat_rate_pct: str | int | Decimal = "15.0",
) -> dict[str, Any]:
    """Compute WGS84 Vincenty geodesic distance and exact-Decimal ride/delivery fare."""
    p_lat = float(_dec(pickup_lat, "pickup_lat"))
    p_lon = float(_dec(pickup_lon, "pickup_lon"))
    d_lat = float(_dec(dropoff_lat, "dropoff_lat"))
    d_lon = float(_dec(dropoff_lon, "dropoff_lon"))
    base = _dec(base_fare, "base_fare")
    rate = _dec(per_km_rate, "per_km_rate")
    surge = _dec(surge_multiplier, "surge_multiplier")
    vat_pct = _dec(vat_rate_pct, "vat_rate_pct")

    dist_m = Decimal(f"{vincenty_wgs84_distance_m(p_lat, p_lon, d_lat, d_lon):.3f}")
    dist_km = (dist_m / Decimal("1000")).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    subtotal = _q2((base + dist_km * rate) * surge)
    vat_amt = _q2(subtotal * vat_pct / Decimal("100"))

    return {
        "distance_meters": str(dist_m),
        "distance_km": str(dist_km),
        "subtotal_ex_vat": str(subtotal),
        "vat_amount": str(vat_amt),
        "total_fare_inc_vat": str(_q2(subtotal + vat_amt)),
    }


def audit_uk_tfl_phv_booking(booking: dict[str, Any]) -> dict[str, Any]:
    """Audit a London / UK Private Hire Vehicle (PHV) dispatch record against TfL PHV regulations."""
    errors: list[str] = []
    if booking.get("contract_model") != "PRINCIPAL":
        errors.append("TfL PHV High Court mandate requires operator to contract as 'PRINCIPAL' (agency model prohibited in London)")

    for req_field in ("operator_licence_no", "driver_pco_badge_no", "vehicle_phv_disc_no"):
        if not str(booking.get(req_field, "")).strip():
            errors.append(f"Missing mandatory TfL PHV statutory record field: {req_field}")

    booked_at = dt.datetime.fromisoformat(str(booking["booking_accepted_at"]).replace("Z", "+00:00"))
    pickup_at = dt.datetime.fromisoformat(str(booking["scheduled_pickup_at"]).replace("Z", "+00:00"))
    if pickup_at < booked_at:
        errors.append("Illegal plying-for-hire: scheduled_pickup_at cannot precede operator booking_accepted_at")

    cont_hours = _dec(booking.get("driver_continuous_driving_hours", "0"), "driver_continuous_driving_hours")
    if cont_hours > Decimal("5.5"):
        errors.append(f"Driver fatigue violation: continuous driving {cont_hours}h exceeds 5.5h break threshold")

    fare_net = _dec(booking.get("net_fare_gbp", "0"), "net_fare_gbp")
    vat_20 = _q2(fare_net * Decimal("0.20"))
    return {
        "compliant": len(errors) == 0,
        "authority": "UK-TfL-PHV",
        "net_fare_gbp": str(_q2(fare_net)),
        "principal_vat_20pct_gbp": str(vat_20),
        "gross_passenger_fare_gbp": str(_q2(fare_net + vat_20)),
        "errors": errors,
    }


def reconcile_cod_manifest(
    *,
    shipments: list[dict[str, Any]],
    courier_remitted_cash: str | int | Decimal,
    vat_rate_pct: str | int | Decimal = "14.0",
) -> dict[str, Any]:
    """Reconcile a last-mile courier's Cash-on-Delivery (COD) & Return-to-Origin (RTO) manifest."""
    remitted = _dec(courier_remitted_cash, "courier_remitted_cash")
    vat_pct = _dec(vat_rate_pct, "vat_rate_pct") / Decimal("100")

    expected_cash = Decimal("0.00")
    card_collected = Decimal("0.00")
    total_shipping_fees_ex_vat = Decimal("0.00")
    rto_count = 0

    for idx, sh in enumerate(shipments):
        status = str(sh["status"]).upper()
        cod_amt = _dec(sh.get("cod_amount", "0"), f"shipments[{idx}].cod_amount")
        ship_fee = _dec(sh.get("shipping_fee_ex_vat", "0"), f"shipments[{idx}].shipping_fee_ex_vat")
        rto_fee = _dec(sh.get("rto_fee_ex_vat", "0"), f"shipments[{idx}].rto_fee_ex_vat")

        if status == "DELIVERED_CASH":
            expected_cash += cod_amt
            total_shipping_fees_ex_vat += ship_fee
        elif status == "DELIVERED_POS_CARD":
            card_collected += cod_amt
            total_shipping_fees_ex_vat += ship_fee
        elif status == "RTO_REFUSED":
            rto_count += 1
            total_shipping_fees_ex_vat += rto_fee
        else:
            raise ValueError(f"Unsupported shipment status: {status!r}")

    shipping_vat = _q2(total_shipping_fees_ex_vat * vat_pct)
    gross_Collected = expected_cash + card_collected
    merchant_net_payout = _q2(gross_Collected - total_shipping_fees_ex_vat - shipping_vat)
    cash_variance = _q2(remitted - expected_cash)

    return {
        "expected_courier_cash": str(_q2(expected_cash)),
        "courier_remitted_cash": str(_q2(remitted)),
        "courier_cash_variance": str(cash_variance),
        "cash_balanced": cash_variance == Decimal("0.00"),
        "pos_card_collected": str(_q2(card_collected)),
        "rto_refused_count": rto_count,
        "shipping_and_rto_fees_inc_vat": str(_q2(total_shipping_fees_ex_vat + shipping_vat)),
        "merchant_net_settlement": str(merchant_net_payout),
    }
