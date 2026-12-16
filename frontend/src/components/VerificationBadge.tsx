import type { VerificationStatus } from "../types";

const LABELS: Record<VerificationStatus, string> = {
  VERIFIED: "Verified",
  PARTIALLY_VERIFIED: "Partially verified",
  UNVERIFIED: "Unverified",
};

export function verificationLabel(status: VerificationStatus): string {
  return LABELS[status] ?? status;
}

interface VerificationBadgeProps {
  status: VerificationStatus;
  title?: string;
}

/**
 * Compact evidence state for a master record. Kept deliberately textual so a
 * quick-added UNVERIFIED record can never be mistaken for verified data.
 */
export function VerificationBadge({ status, title }: VerificationBadgeProps) {
  return (
    <span
      className={`verification-pill verification-${status.toLowerCase()}`}
      title={title}
    >
      {verificationLabel(status)}
    </span>
  );
}
