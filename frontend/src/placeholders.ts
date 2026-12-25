/**
 * Reserved non-operational placeholder master codes approved for OFI staging.
 * These identify placeholders and must never be treated as real masters.
 */
export const PLACEHOLDER_SERVICE_COMPANY_CODE = "UNASSIGNED";
export const PLACEHOLDER_SERVICE_TYPE_CODE = "NOT_RECORDED";
export const PLACEHOLDER_RIG_CODE = "UNASSIGNED";

export function isPlaceholderServiceCompany(company: { code: string }): boolean {
  return company.code === PLACEHOLDER_SERVICE_COMPANY_CODE;
}

export function isPlaceholderServiceType(type: { code: string }): boolean {
  return type.code === PLACEHOLDER_SERVICE_TYPE_CODE;
}

export function isPlaceholderRig(rig: { code: string }): boolean {
  return rig.code === PLACEHOLDER_RIG_CODE;
}
