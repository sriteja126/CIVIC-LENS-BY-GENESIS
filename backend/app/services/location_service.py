import re
from typing import Any, Dict, Optional

import httpx
from fastapi import HTTPException
from shapely.geometry import Point, shape
from sqlalchemy.orm import Session

from ..data.telangana_mandals import TELANGANA_DISTRICTS_MANDALS, find_district_mandal_from_text
from ..models import Municipality, Ward
from .duplicate_service import haversine_meters


def _match_telangana_from_osm(osm: Dict[str, Any]) -> tuple[Optional[str], Optional[str], str]:
    """Maps live OpenStreetMap Nominatim address fields to canonical Telangana (district, mandal, confidence)."""
    display = osm.get("display_name") or ""
    d_match, m_match = find_district_mandal_from_text(display)
    if d_match and m_match:
        return d_match, m_match, "verified"

    raw_county = (osm.get("county") or osm.get("ward_name") or "").strip()
    raw_dist = (osm.get("municipality_name") or osm.get("state") or "").strip()
    # Try normalized matching against canonical district names
    for dist_name, mandals in TELANGANA_DISTRICTS_MANDALS.items():
        dist_clean = dist_name.lower().replace("-", " ").replace(" district", "")
        haystack = f"{raw_dist} {display}".lower().replace("-", " ")
        if dist_clean in haystack:
            for mandal_name in mandals:
                if mandal_name.lower() in f"{raw_county} {display}".lower():
                    return dist_name, mandal_name, "verified"
            return dist_name, None, "partial"

    return None, None, "uncertain"


def validate_district_mandal_pair(district: Optional[str], mandal: Optional[str]) -> Optional[str]:
    """Returns an error message if district and mandal are both provided but inconsistent."""
    if district and mandal:
        valid_mandals = TELANGANA_DISTRICTS_MANDALS.get(district)
        if not valid_mandals:
            return f"District '{district}' is not a valid Telangana district."
        if mandal not in valid_mandals:
            return f"Mandal '{mandal}' does not belong to district '{district}'."
    elif mandal and not district:
        return "Please select a district matching the chosen mandal."
    return None


async def verify_coordinates_match_location(
    latitude: float,
    longitude: float,
    district: Optional[str],
    mandal: Optional[str],
    ward: Optional[Ward] = None,
) -> Dict[str, Any]:
    """
    Validates selected (district, mandal, ward) against real GPS coordinates.
    Returns status: 'verified' | 'mismatch' | 'uncertain'.
    """
    pair_err = validate_district_mandal_pair(district, mandal)
    if pair_err:
        return {"status": "mismatch", "message": pair_err, "detected_district": None, "detected_mandal": None}

    if ward and ward.boundary_geojson:
        try:
            poly = shape(ward.boundary_geojson)
            if not poly.contains(Point(longitude, latitude)):
                # Only treat as mismatch if user explicitly picked a ward far outside (> 1.5km) its boundary
                dist_m = haversine_meters(latitude, longitude, ward.center_lat, ward.center_lng)
                if dist_m > 1500.0:
                    return {
                        "status": "mismatch",
                        "message": f"GPS coordinates are {int(dist_m)}m outside the '{ward.name}' ward boundary.",
                        "detected_district": None,
                        "detected_mandal": None,
                    }
        except Exception:
            pass

    if not district and not mandal:
        return {
            "status": "uncertain",
            "message": "No district/mandal selected for boundary validation.",
            "detected_district": None,
            "detected_mandal": None,
        }

    try:
        osm = await reverse_geocode_osm(latitude, longitude)
    except HTTPException:
        return {
            "status": "uncertain",
            "message": "Live administrative boundary verification service is currently unavailable; location could not be verified automatically.",
            "detected_district": None,
            "detected_mandal": None,
        }

    det_dist, det_mandal, match_conf = _match_telangana_from_osm(osm)
    if match_conf == "verified" and det_dist and det_mandal:
        if mandal and det_mandal.lower() != mandal.lower():
            return {
                "status": "mismatch",
                "message": (
                    f"Location mismatch: GPS coordinates fall in {det_mandal} Mandal ({det_dist}), "
                    f"not {mandal} Mandal ({district})."
                ),
                "detected_district": det_dist,
                "detected_mandal": det_mandal,
            }
        if district and det_dist.lower() != district.lower():
            return {
                "status": "mismatch",
                "message": (
                    f"Location mismatch: GPS coordinates fall in {det_dist} district, "
                    f"not {district} district."
                ),
                "detected_district": det_dist,
                "detected_mandal": det_mandal,
            }
        return {
            "status": "verified",
            "message": f"Coordinates verified within {det_mandal} Mandal, {det_dist}.",
            "detected_district": det_dist,
            "detected_mandal": det_mandal,
        }

    return {
        "status": "uncertain",
        "message": "Administrative boundary data is incomplete for these exact coordinates; please double-check your selected district and mandal.",
        "detected_district": det_dist,
        "detected_mandal": det_mandal,
    }


def _find_ward_by_polygon(db: Session, latitude: float, longitude: float) -> Optional[Ward]:
    pt = Point(longitude, latitude)
    for w in db.query(Ward).all():
        if w.boundary_geojson:
            try:
                poly = shape(w.boundary_geojson)
                if poly.contains(pt):
                    return w
            except Exception:
                continue
    return None


async def reverse_geocode_osm(latitude: float, longitude: float) -> Dict[str, Any]:
    """Queries live OpenStreetMap Nominatim reverse geocoding for real locality/ward metadata."""
    url = "https://nominatim.openstreetmap.org/reverse"
    params = {
        "format": "jsonv2",
        "lat": latitude,
        "lon": longitude,
        "addressdetails": 1,
        "zoom": 16,
    }
    headers = {"User-Agent": "CivicLens/1.0 (civic-governance-platform)"}
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url, params=params, headers=headers)
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                f"Unable to reach live OpenStreetMap reverse-geocoding service ({exc}). "
                "Please enter your actual ward/locality name manually."
            ),
        ) from exc

    if not data or data.get("error"):
        raise HTTPException(
            status_code=404,
            detail="No OpenStreetMap address found for these GPS coordinates. Please enter your ward/locality manually.",
        )

    addr = data.get("address") or {}
    ward_name = (
        addr.get("suburb")
        or addr.get("neighbourhood")
        or addr.get("city_district")
        or addr.get("quarter")
        or addr.get("borough")
        or addr.get("village")
        or addr.get("town")
        or addr.get("road")
    )
    municipality_name = (
        addr.get("city")
        or addr.get("town")
        or addr.get("municipality")
        or addr.get("county")
        or addr.get("state_district")
        or addr.get("state")
    )
    if not ward_name or not municipality_name:
        raise HTTPException(
            status_code=422,
            detail="OpenStreetMap did not return a complete locality/municipality for these coordinates. Please enter your ward manually.",
        )

    return {
        "ward_name": ward_name.strip(),
        "municipality_name": municipality_name.strip(),
        "state": (addr.get("state") or "Unknown").strip(),
        "country": (addr.get("country") or "Unknown").strip(),
        "house_number": addr.get("house_number"),
        "road": addr.get("road"),
        "neighbourhood": addr.get("neighbourhood"),
        "suburb": addr.get("suburb"),
        "county": addr.get("county"),
        "postcode": addr.get("postcode"),
        "display_name": data.get("display_name"),
    }


async def resolve_ward_from_coordinates(db: Session, latitude: float, longitude: float) -> Dict[str, Any]:
    """
    Resolves a citizen's real GPS coordinates to a verified Ward:
    1. Checks GeoJSON ward boundaries already stored in the database.
    2. Otherwise queries live OpenStreetMap Nominatim and persists the real Municipality & Ward.
    Never returns dummy or hardcoded fallback data.
    """
    poly_ward = _find_ward_by_polygon(db, latitude, longitude)
    if poly_ward:
        muni = db.query(Municipality).filter(Municipality.id == poly_ward.municipality_id).first()
        full_addr = poly_ward.name
        addr_details = {"locality": poly_ward.name, "municipality": muni.name if muni else None}
        osm_display = None
        det_dist, det_mandal = None, None
        try:
            osm = await reverse_geocode_osm(latitude, longitude)
            full_addr = osm.get("display_name") or full_addr
            osm_display = osm.get("display_name")
            det_dist, det_mandal, _ = _match_telangana_from_osm(osm)
            addr_details = {
                "house_number": osm.get("house_number"),
                "road": osm.get("road"),
                "locality": osm["ward_name"],
                "municipality": osm["municipality_name"],
                "state": osm["state"],
                "postcode": osm.get("postcode"),
                "country": osm["country"],
            }
        except HTTPException:
            pass
        return {
            "ward": {
                "id": poly_ward.id,
                "municipality_id": poly_ward.municipality_id,
                "ward_number": poly_ward.ward_number,
                "name": poly_ward.name,
                "center_lat": poly_ward.center_lat,
                "center_lng": poly_ward.center_lng,
            },
            "municipality": {
                "id": muni.id,
                "name": muni.name,
                "state": muni.state,
                "country": muni.country,
            }
            if muni
            else None,
            "district": det_dist,
            "mandal": det_mandal,
            "validation_status": "verified" if (det_dist and det_mandal) else "uncertain",
            "validation_message": (
                f"Detected {det_mandal} Mandal, {det_dist}."
                if (det_dist and det_mandal)
                else "Ward polygon matched; Telangana district/mandal boundary not confirmed."
            ),
            "full_address": full_addr,
            "address_label": full_addr,
            "address_details": addr_details,
            "osm_display_name": osm_display,
            "resolution_source": "ward_boundary_geojson",
        }

    osm = await reverse_geocode_osm(latitude, longitude)

    # Find or create real municipality from OSM result
    muni = (
        db.query(Municipality)
        .filter(Municipality.name.ilike(osm["municipality_name"]))
        .first()
    )
    if not muni:
        muni = Municipality(
            name=osm["municipality_name"],
            state=osm["state"],
            country=osm["country"],
            center_lat=latitude,
            center_lng=longitude,
        )
        db.add(muni)
        db.flush()

    # Check if a ward with this real name or within 1.2km in this municipality already exists
    existing_wards = db.query(Ward).filter(Ward.municipality_id == muni.id).all()
    matched_ward = None
    for w in existing_wards:
        if w.name.lower() == osm["ward_name"].lower():
            matched_ward = w
            break
        if haversine_meters(latitude, longitude, w.center_lat, w.center_lng) <= 1200.0:
            matched_ward = w
            break

    if not matched_ward:
        next_num = len(existing_wards) + 1
        code = f"LOC-{next_num:02d}"
        # Ensure unique ward_number in municipality
        existing_nums = {w.ward_number for w in existing_wards}
        while code in existing_nums:
            next_num += 1
            code = f"LOC-{next_num:02d}"

        matched_ward = Ward(
            municipality_id=muni.id,
            ward_number=code,
            name=osm["ward_name"],
            center_lat=latitude,
            center_lng=longitude,
        )
        db.add(matched_ward)
        db.flush()

    db.commit()
    db.refresh(matched_ward)

    full_address = osm.get("display_name") or ", ".join(
        p
        for p in [
            osm.get("house_number"),
            osm.get("road"),
            osm.get("neighbourhood"),
            osm["ward_name"],
            osm["municipality_name"],
            osm.get("county"),
            osm["state"],
            osm.get("postcode"),
            osm["country"],
        ]
        if p
    )
    det_dist, det_mandal, match_conf = _match_telangana_from_osm(osm)
    return {
        "ward": {
            "id": matched_ward.id,
            "municipality_id": matched_ward.municipality_id,
            "ward_number": matched_ward.ward_number,
            "name": matched_ward.name,
            "center_lat": matched_ward.center_lat,
            "center_lng": matched_ward.center_lng,
        },
        "municipality": {
            "id": muni.id,
            "name": muni.name,
            "state": muni.state,
            "country": muni.country,
        },
        "district": det_dist,
        "mandal": det_mandal,
        "validation_status": "verified" if match_conf == "verified" else "uncertain",
        "validation_message": (
            f"Verified location: {det_mandal} Mandal, {det_dist}."
            if match_conf == "verified"
            else "Coordinates geocoded, but exact Telangana district/mandal mapping is uncertain. Please verify manually."
        ),
        "full_address": full_address,
        "address_label": full_address,
        "address_details": {
            "house_number": osm.get("house_number"),
            "road": osm.get("road"),
            "locality": osm["ward_name"],
            "municipality": osm["municipality_name"],
            "district": det_dist,
            "mandal": det_mandal,
            "state": osm["state"],
            "postcode": osm.get("postcode"),
            "country": osm["country"],
        },
        "osm_display_name": osm.get("display_name"),
        "resolution_source": "openstreetmap_nominatim",
    }


def ensure_manual_ward(
    db: Session,
    ward_name: str,
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
) -> Optional[Ward]:
    cleaned = re.sub(r"\s+", " ", (ward_name or "").strip())
    if not cleaned:
        return None
    existing = db.query(Ward).filter(Ward.name.ilike(cleaned)).first()
    if existing:
        return existing

    muni = db.query(Municipality).first()
    if not muni:
        return None

    existing_wards = db.query(Ward).filter(Ward.municipality_id == muni.id).all()
    next_num = len(existing_wards) + 1
    code = f"W-{next_num:02d}"
    existing_nums = {w.ward_number for w in existing_wards}
    while code in existing_nums:
        next_num += 1
        code = f"W-{next_num:02d}"

    ward = Ward(
        municipality_id=muni.id,
        ward_number=code,
        name=cleaned,
        center_lat=latitude if latitude is not None else muni.center_lat,
        center_lng=longitude if longitude is not None else muni.center_lng,
    )
    db.add(ward)
    db.flush()
    return ward
