from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..data.ghmc_wards import OFFICIAL_ULB_WARDS
from ..data.telangana_mandals import MANDAL_LOCALITIES, TELANGANA_DISTRICTS_MANDALS
from ..data.telangana_ulbs import TELANGANA_ULBS_BY_DISTRICT
from ..database import get_db
from ..models import Ward
from ..services.location_service import resolve_ward_from_coordinates, verify_coordinates_match_location

router = APIRouter(prefix="/api/location", tags=["Location & GPS"])


class ResolveWardRequest(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class ValidateLocationRequest(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    district: Optional[str] = None
    mandal: Optional[str] = None
    ward_id: Optional[str] = None


@router.get("/telangana-districts")
def list_telangana_districts(district: Optional[str] = None):
    if district:
        mandals = TELANGANA_DISTRICTS_MANDALS.get(district)
        if mandals is None:
            raise HTTPException(status_code=404, detail=f"District '{district}' not found in Telangana mapping.")
        return {"district": district, "mandals": mandals}
    return {
        "districts": sorted(TELANGANA_DISTRICTS_MANDALS.keys()),
        "mandals_by_district": TELANGANA_DISTRICTS_MANDALS,
        "localities_by_mandal": MANDAL_LOCALITIES,
    }


@router.get("/telangana-ulbs")
def list_telangana_ulbs(district: Optional[str] = None):
    if district:
        ulbs = TELANGANA_ULBS_BY_DISTRICT.get(district)
        if ulbs is None:
            raise HTTPException(status_code=404, detail=f"District '{district}' not found.")
        return {"district": district, "ulbs": ulbs}
    return {
        "districts": sorted(TELANGANA_ULBS_BY_DISTRICT.keys()),
        "ulbs_by_district": TELANGANA_ULBS_BY_DISTRICT,
    }


@router.get("/ulb-wards")
def get_ulb_wards(ulb: str, district: Optional[str] = None, db: Session = Depends(get_db)):
    """Returns official wards strictly belonging to the requested Telangana ULB. Never leaks another city's wards."""
    ulb_clean = (ulb or "").strip()
    if not ulb_clean:
        return {"ulb": "", "district": district, "data_available": False, "wards": [], "message": "Select a municipality first."}

    # 1. Official GHMC 150-ward delimitation
    if ulb_clean in OFFICIAL_ULB_WARDS:
        return {
            "ulb": ulb_clean,
            "district": district or "Hyderabad",
            "data_available": True,
            "source": "Official GHMC 150-ward delimitation",
            "wards": OFFICIAL_ULB_WARDS[ulb_clean],
        }

    # 2. Ghatkesar Municipality localities (only when Ghatkesar Municipality is specifically selected)
    if ulb_clean.lower() == "ghatkesar municipality":
        locs = MANDAL_LOCALITIES.get("Ghatkesar", [])
        return {
            "ulb": ulb_clean,
            "district": district or "Medchal-Malkajgiri",
            "data_available": bool(locs),
            "source": "CivicLens Telangana locality mapping (Ghatkesar)",
            "wards": [{"ward_number": f"LOC-{i+1:02d}", "name": name} for i, name in enumerate(locs)],
        }

    # 3. Check if this exact ULB has real wards registered in the database
    from ..models import Municipality, Ward
    db_muni = db.query(Municipality).filter(Municipality.name.ilike(ulb_clean)).first()
    if db_muni:
        db_wards = db.query(Ward).filter(Ward.municipality_id == db_muni.id).order_by(Ward.ward_number.asc()).all()
        if db_wards:
            return {
                "ulb": ulb_clean,
                "district": district,
                "data_available": True,
                "source": "CivicLens Database Municipality Wards",
                "wards": [{"id": w.id, "ward_number": w.ward_number, "name": w.name} for w in db_wards],
            }

    return {
        "ulb": ulb_clean,
        "district": district,
        "data_available": False,
        "source": None,
        "wards": [],
        "message": "Ward data unavailable",
    }


@router.post("/resolve-ward")
async def resolve_ward_endpoint(payload: ResolveWardRequest, db: Session = Depends(get_db)):
    return await resolve_ward_from_coordinates(db, payload.latitude, payload.longitude)


@router.post("/validate-location")
async def validate_location_endpoint(payload: ValidateLocationRequest, db: Session = Depends(get_db)):
    ward = db.query(Ward).filter(Ward.id == payload.ward_id).first() if payload.ward_id else None
    return await verify_coordinates_match_location(
        latitude=payload.latitude,
        longitude=payload.longitude,
        district=(payload.district or "").strip() or None,
        mandal=(payload.mandal or "").strip() or None,
        ward=ward,
    )
