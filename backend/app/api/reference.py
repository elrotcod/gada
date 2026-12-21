"""Reference, navigation and company directory API."""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import (
    BootstrapResponse,
    CompanyCreate,
    CompanyUpdate,
    CustomerCreate,
    CustomerRef,
    CustomerUpdate,
    HierarchyTree,
    ProjectCreate,
    ProjectRef,
    ProjectUpdate,
    RigCreate,
    RigOwnerCreate,
    RigOwnerRef,
    RigOwnerUpdate,
    RigRef,
    RigUpdate,
    ServiceCompanyRead,
    ServiceTypeCreate,
    ServiceTypeRead,
)
from app.services import companies as company_service
from app.services import master as master_service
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


@router.post(
    "/service-types",
    response_model=ServiceTypeRead,
    status_code=status.HTTP_201_CREATED,
)
def create_service_type(
    payload: ServiceTypeCreate, db: Session = Depends(get_db)
):
    return master_service.create_service_type(db, payload)


@router.get("/rig-owners", response_model=list[RigOwnerRef])
def list_rig_owners(
    q: str | None = None,
    country_id: int | None = None,
    db: Session = Depends(get_db),
):
    return master_service.list_rig_owners(db, q=q, country_id=country_id)


@router.post(
    "/rig-owners",
    response_model=RigOwnerRef,
    status_code=status.HTTP_201_CREATED,
)
def create_rig_owner(
    payload: RigOwnerCreate, db: Session = Depends(get_db)
):
    return master_service.create_rig_owner(db, payload)


@router.patch("/rig-owners/{owner_id}", response_model=RigOwnerRef)
def update_rig_owner(
    owner_id: int,
    payload: RigOwnerUpdate,
    db: Session = Depends(get_db),
):
    return master_service.update_rig_owner(db, owner_id, payload)


@router.get("/customers", response_model=list[CustomerRef])
def list_customers(
    q: str | None = None,
    country_id: int | None = None,
    db: Session = Depends(get_db),
):
    return master_service.list_customers(db, q=q, country_id=country_id)


@router.post(
    "/customers",
    response_model=CustomerRef,
    status_code=status.HTTP_201_CREATED,
)
def create_customer(payload: CustomerCreate, db: Session = Depends(get_db)):
    return master_service.create_customer(db, payload)


@router.patch("/customers/{customer_id}", response_model=CustomerRef)
def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    db: Session = Depends(get_db),
):
    return master_service.update_customer(db, customer_id, payload)


@router.get("/rigs", response_model=list[RigRef])
def list_rigs(
    q: str | None = None,
    country_id: int | None = None,
    customer_id: int | None = None,
    rig_owner_id: int | None = None,
    db: Session = Depends(get_db),
):
    return master_service.list_rigs(
        db,
        q=q,
        country_id=country_id,
        customer_id=customer_id,
        rig_owner_id=rig_owner_id,
    )


@router.post("/rigs", response_model=RigRef, status_code=status.HTTP_201_CREATED)
def create_rig(payload: RigCreate, db: Session = Depends(get_db)):
    return master_service.create_rig(db, payload)


@router.patch("/rigs/{rig_id}", response_model=RigRef)
def update_rig(
    rig_id: int,
    payload: RigUpdate,
    db: Session = Depends(get_db),
):
    return master_service.update_rig(db, rig_id, payload)


@router.get("/projects", response_model=list[ProjectRef])
def list_projects(
    q: str | None = None,
    rig_id: int | None = None,
    customer_id: int | None = None,
    db: Session = Depends(get_db),
):
    return master_service.list_projects(
        db, q=q, rig_id=rig_id, customer_id=customer_id
    )


@router.post(
    "/projects",
    response_model=ProjectRef,
    status_code=status.HTTP_201_CREATED,
)
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)):
    return master_service.create_project(db, payload)


@router.patch("/projects/{project_id}", response_model=ProjectRef)
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
):
    return master_service.update_project(db, project_id, payload)


@router.get("/source-systems")
def source_systems(db: Session = Depends(get_db)):
    return reference_service.list_source_systems(db)
