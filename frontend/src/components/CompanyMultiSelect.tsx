import { useMemo, useState } from "react";
import type { Company } from "../types";
import { CloseIcon, PlusIcon } from "./icons";
import { VerificationBadge } from "./VerificationBadge";
import { PlaceholderTag } from "./PlaceholderTag";
import { isPlaceholderServiceCompany } from "../placeholders";

interface CompanyMultiSelectProps {
  companies: Company[];
  selectedIds: number[];
  primaryId?: number | null;
  onChange: (ids: number[]) => void;
  onPrimaryChange?: (id: number) => void;
  onCreate: () => void;
}

/**
 * Multi-company picker. The primary company is explicit (the stored
 * service_company_id on an activity), not an array-position side effect.
 * Every selected company contributes a bar to the Gantt and a union of
 * allowed service types.
 */
export function CompanyMultiSelect({
  companies,
  selectedIds,
  primaryId,
  onChange,
  onPrimaryChange,
  onCreate,
}: CompanyMultiSelectProps) {
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);

  const byId = useMemo(
    () => new Map(companies.map((company) => [company.id, company])),
    [companies],
  );
  const selected = selectedIds
    .map((id) => byId.get(id))
    .filter((company): company is Company => company != null);
  const primary = primaryId ?? selectedIds[0] ?? null;

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return companies
      .filter((company) => company.is_active !== false)
      .filter((company) => !selectedIds.includes(company.id))
      .filter(
        (company) =>
          !needle ||
          `${company.name} ${company.code}`
            .toLowerCase()
            .includes(needle),
      )
      .slice(0, 40);
  }, [companies, query, selectedIds]);

  function add(company: Company) {
    onChange([...selectedIds, company.id]);
    setQuery("");
    setOpen(false);
  }

  function remove(companyId: number) {
    onChange(selectedIds.filter((id) => id !== companyId));
  }

  return (
    <div className="company-multi">
      <div className="company-multi-selected">
        {selected.map((company) => (
          <span className="company-chip" key={company.id}>
            <span
              className="company-chip-swatch"
              style={{
                background: company.color,
                boxShadow: `inset 0 0 0 2px ${company.accent_color}`,
              }}
            />
            <span className="company-chip-copy">
              <strong>{company.name}</strong>
              <em>
                {company.id === primary
                  ? "Primary"
                  : `${company.service_types.length} service type${
                      company.service_types.length === 1 ? "" : "s"
                    }`}
                {company.is_active === false ? " · Inactive" : ""}
              </em>
            </span>
            {isPlaceholderServiceCompany(company) && <PlaceholderTag />}
            {company.id !== primary && onPrimaryChange && (
              <button
                type="button"
                className="company-chip-primary"
                aria-label={`Make ${company.name} primary`}
                title={`Make ${company.name} the primary company`}
                onClick={() => onPrimaryChange(company.id)}
              >
                Make primary
              </button>
            )}
            <button
              type="button"
              className="company-chip-remove"
              aria-label={`Remove ${company.name}`}
              disabled={selected.length === 1}
              title={
                selected.length === 1
                  ? "At least one service company is required"
                  : `Remove ${company.name}`
              }
              onClick={() => remove(company.id)}
            >
              <CloseIcon width={11} height={11} />
            </button>
          </span>
        ))}
      </div>

      <div className="company-multi-picker">
        <input
          type="text"
          autoComplete="off"
          placeholder="Search service companies…"
          value={query}
          onFocus={() => setOpen(true)}
          onBlur={() => window.setTimeout(() => setOpen(false), 140)}
          onChange={(event) => {
            setQuery(event.target.value);
            setOpen(true);
          }}
        />
        <button
          type="button"
          className="button button-subtle company-multi-add"
          onClick={onCreate}
        >
          <PlusIcon width={13} height={13} />
          New company
        </button>

        {open && (
          <div className="search-select-menu company-multi-menu">
            {filtered.map((company) => (
              <button
                key={company.id}
                type="button"
                className="search-select-option"
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => add(company)}
              >
                <span className="search-select-option-main">
                  <strong>{company.name}</strong>
                  <em>
                    {company.code} · {company.service_types.length} service type
                    {company.service_types.length === 1 ? "" : "s"}
                    {company.is_active ? "" : " · inactive"}
                  </em>
                </span>
                <span className="search-select-option-badges">
                  {isPlaceholderServiceCompany(company) && <PlaceholderTag />}
                  <VerificationBadge
                    status={company.verification_status}
                    title={
                      company.source_url
                        ? `Source: ${company.source_url}`
                        : "No source URL recorded"
                    }
                  />
                </span>
              </button>
            ))}
            {filtered.length === 0 && (
              <p className="search-select-empty">
                No unselected companies match.
              </p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
