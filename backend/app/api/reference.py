"""Reference, navigation and company directory API."""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import (
    BootstrapResponse,
    CompanyCreate,
    CompanyUpdate,
    HierarchyTree,
    ServiceCompanyRead,
    ServiceTypeRead,
)
from app.services import companies as company_service
from app.services import reference as reference_service
from app.services.errors import NotFoundError

router = APIRouter(tags=["reference"])


@router.get("/bootstrap", response_model=BootstrapResponse)
def bootstrap(db: Session = Depends(get_db)):
    return reference_service.build_bootstrap(db)


@router.get("/hierarchy/tree", response_model=HierarchyTree)
def hierarchy_tree(db: Session = Depends(get_db)):
    return reference_service.build_hierarchy(db)


@router.get("/companies", response_model=list[ServiceCompanyRead])
def list_companies(db: Session = Depends(get_db)):
    return reference_service.list_companies(db)


@router.post(
    "/companies",
    response_model=ServiceCompanyRead,
    status_code=status.HTTP_201_CREATED,
)
def create_company(payload: CompanyCreate, db: Session = Depends(get_db)):
    return company_service.create_company(db, payload)


@router.patch("/companies/{company_id}", response_model=ServiceCompanyRead)
def update_company(
    company_id: int,
    payload: CompanyUpdate,
    db: Session = Depends(get_db),
):
    return company_service.update_company(db, company_id, payload)


@router.delete("/companies/{company_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_company(company_id: int, db: Session = Depends(get_db)) -> Response:
    company_service.delete_company(db, company_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/service-types", response_model=list[ServiceTypeRead])
def service_types(db: Session = Depends(get_db)):
    bootstrap = reference_service.build_bootstrap(db)
    return bootstrap.service_types


@router.get("/source-systems")
def source_systems(db: Session = Depends(get_db)):
    return reference_service.list_source_systems(db)
