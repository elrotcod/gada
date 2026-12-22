import { useEffect, useId, useMemo, useRef, useState } from "react";
import type { KeyboardEvent, ReactNode } from "react";
import { CloseIcon, PlusIcon } from "./icons";

export interface SearchOption {
  id: number;
  label: string;
  hint?: string;
  badge?: ReactNode;
  searchText?: string;
}

interface SearchSelectProps {
  label: string;
  value: number | null;
  options: SearchOption[];
  placeholder?: string;
  disabled?: boolean;
  clearable?: boolean;
  onChange: (id: number | null) => void;
  onCreate?: () => void;
  createLabel?: string;
  footer?: ReactNode;
}

/**
 * Small accessible searchable picker. Search matches the visible label plus an
 * optional hidden searchText (for example rig owner or country names), so a rig
 * can be found by contractor even when only its name is displayed.
 */
export function SearchSelect({
  label,
  value,
  options,
  placeholder = "Search…",
  disabled = false,
  clearable = true,
  onChange,
  onCreate,
  createLabel = "Add new",
  footer,
}: SearchSelectProps) {
  const inputId = useId();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const blurTimer = useRef<number | null>(null);

  const selected = options.find((option) => option.id === value) ?? null;

  useEffect(() => {
    if (!open) setQuery("");
  }, [open]);

  useEffect(() => {
    if (!open) return;
    setActive(0);
  }, [query, open]);

  useEffect(() => {
    return () => {
      if (blurTimer.current != null) window.clearTimeout(blurTimer.current);
    };
  }, []);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle) return options.slice(0, 80);
    return options
      .filter((option) =>
        `${option.label} ${option.hint ?? ""} ${option.searchText ?? ""}`
          .toLowerCase()
          .includes(needle),
      )
      .slice(0, 80);
  }, [options, query]);

  function choose(option: SearchOption) {
    onChange(option.id);
    setOpen(false);
    setQuery("");
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setOpen(true);
      setActive((current) => Math.min(current + 1, filtered.length - 1));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive((current) => Math.max(current - 1, 0));
    } else if (event.key === "Enter") {
      if (!open) {
        setOpen(true);
        return;
      }
      const option = filtered[active];
      if (option) {
        event.preventDefault();
        choose(option);
      }
    } else if (event.key === "Escape") {
      if (open) {
        event.preventDefault();
        event.stopPropagation();
        event.nativeEvent.stopImmediatePropagation();
        setOpen(false);
      }
    }
  }

  return (
    <div className={`search-select ${disabled ? "is-disabled" : ""}`}>
      <label className="search-select-label" htmlFor={inputId}>
        {label}
      </label>
      <div className="search-select-control">
        <input
          id={inputId}
          type="text"
          role="combobox"
          aria-expanded={open}
          aria-controls={`${inputId}-listbox`}
          autoComplete="off"
          disabled={disabled}
          placeholder={placeholder}
          value={open ? query : selected?.label ?? ""}
          onFocus={() => {
            if (disabled) return;
            if (blurTimer.current != null) window.clearTimeout(blurTimer.current);
            setOpen(true);
          }}
          onBlur={() => {
            blurTimer.current = window.setTimeout(() => setOpen(false), 140);
          }}
          onChange={(event) => {
            setQuery(event.target.value);
            setOpen(true);
          }}
          onKeyDown={handleKeyDown}
        />
        {clearable && value != null && !disabled && (
          <button
            type="button"
            className="search-select-clear"
            aria-label={`Clear ${label}`}
            onClick={() => {
              onChange(null);
              setOpen(false);
            }}
          >
            <CloseIcon width={12} height={12} />
          </button>
        )}
        <span className="search-select-caret" aria-hidden="true">
          ▾
        </span>
      </div>

      {open && !disabled && (
        <div
          className="search-select-menu"
          id={`${inputId}-listbox`}
          role="listbox"
        >
          {filtered.map((option, index) => (
            <button
              key={option.id}
              type="button"
              role="option"
              aria-selected={option.id === value}
              className={`search-select-option ${
                index === active ? "active" : ""
              } ${option.id === value ? "selected" : ""}`}
              onMouseEnter={() => setActive(index)}
              onMouseDown={(event) => event.preventDefault()}
              onClick={() => choose(option)}
            >
              <span className="search-select-option-main">
                <strong>{option.label}</strong>
                {option.hint && <em>{option.hint}</em>}
              </span>
              {option.badge}
            </button>
          ))}
          {filtered.length === 0 && (
            <p className="search-select-empty">No matching records.</p>
          )}
          {onCreate && (
            <button
              type="button"
              className="search-select-create"
              onMouseDown={(event) => event.preventDefault()}
              onClick={() => {
                setOpen(false);
                onCreate();
              }}
            >
              <PlusIcon width={13} height={13} />
              {createLabel}
              {query.trim() ? `: “${query.trim()}”` : ""}
            </button>
          )}
          {footer}
        </div>
      )}
    </div>
  );
}
