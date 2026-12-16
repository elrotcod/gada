"""Shared enumerations for GADA.

The GADA review status is deliberately separate from any source/ADI status.
Source status is stored as free text on each activity so an upstream system can
change its vocabulary without forcing a migration of the operational model.
"""

from enum import Enum


class ActivityStatus(str, Enum):
    CONFIRMED = "CONFIRMED"
    PLANNED = "PLANNED"
    PROPOSED = "PROPOSED"
    WATCHLIST = "WATCHLIST"


class SyncStatus(str, Enum):
    MANUAL = "MANUAL"
    SYNCED = "SYNCED"
    PENDING_REVIEW = "PENDING_REVIEW"
    OVERRIDDEN = "OVERRIDDEN"
    CONFLICT = "CONFLICT"
    STALE = "STALE"
    ERROR = "ERROR"


class ServiceGroup(str, Enum):
    ML = "ML"
    MWD = "MWD"
    LWD = "LWD"
    DD = "DD"
    OTHERS = "OTHERS"


class VerificationStatus(str, Enum):
    """Confidence in a master record, based on public evidence.

    VERIFIED records are supported by an authoritative source captured in
    ``source_url``. PARTIALLY VERIFIED records have a credible identity but one
    or more attributes (location, contract, ownership) remain unconfirmed.
    UNVERIFIED records are retained samples or placeholders and must not be
    treated as operational fact.
    """

    VERIFIED = "VERIFIED"
    PARTIALLY_VERIFIED = "PARTIALLY_VERIFIED"
    UNVERIFIED = "UNVERIFIED"


class QueueStatus(str, Enum):
    PENDING = "PENDING"
    APPLIED = "APPLIED"
    DUPLICATE = "DUPLICATE"
    SKIPPED = "SKIPPED"
    ERROR = "ERROR"


class SourceKind(str, Enum):
    MANUAL = "MANUAL"
    ADI_API = "ADI_API"
    EXTERNAL_API = "EXTERNAL_API"
    EXCEL_IMPORT = "EXCEL_IMPORT"


class ChangeType(str, Enum):
    UPSERT = "UPSERT"
    REMOVED = "REMOVED"
