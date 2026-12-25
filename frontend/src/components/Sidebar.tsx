import { useEffect, useState } from "react";
import type {
  Selection,
  SelectionLevel,
  TreeCountry,
  TreeCustomer,
  TreeProject,
  TreeRegion,
  TreeRig,
} from "../types";
import {
  BuildingIcon,
  ChevronDownIcon,
  ChevronRightIcon,
  FolderIcon,
  GlobeIcon,
  MapPinIcon,
  RigIcon,
} from "./icons";
import { CloseIcon } from "./icons";
import { PlaceholderTag } from "./PlaceholderTag";
import { isPlaceholderRig } from "../placeholders";

interface SidebarProps {
  tree: TreeRegion[];
  selection: Selection;
  open: boolean;
  onSelect: (selection: Selection) => void;
  onClose: () => void;
}

function keyFor(level: SelectionLevel, id: number): string {
  return `${level}-${id}`;
}

function unassignedKeyFor(countryId: number): string {
  return `unassigned-${countryId}`;
}

const UNASSIGNED_LABEL = "Unassigned / Unknown Customer";

function LevelIcon({ level }: { level: SelectionLevel }) {
  const props = { width: 15, height: 15 };
  switch (level) {
    case "region":
      return <GlobeIcon {...props} />;
    case "country":
      return <MapPinIcon {...props} />;
    case "customer":
      return <BuildingIcon {...props} />;
    case "rig":
      return <RigIcon {...props} />;
    case "project":
      return <FolderIcon {...props} />;
    default:
      return <GlobeIcon {...props} />;
  }
}

export function Sidebar({
  tree,
  selection,
  open,
  onSelect,
  onClose,
}: SidebarProps) {
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [didInitialise, setDidInitialise] = useState(false);

  useEffect(() => {
    if (didInitialise || tree.length === 0) return;
    const oceania = tree.find((region) => region.code === "OC") ?? tree[0];
    const next = new Set<string>([keyFor("region", oceania.id)]);
    const australia = oceania.countries.find((country) => country.code === "AU");
    if (australia) next.add(keyFor("country", australia.id));
    setExpanded(next);
    setDidInitialise(true);
  }, [tree, didInitialise]);

  const toggleKey = (key: string) => {
    setExpanded((current) => {
      const next = new Set(current);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  };

  const toggle = (level: SelectionLevel, id: number) =>
    toggleKey(keyFor(level, id));

  const expandAll = () => {
    const keys = new Set<string>();
    for (const region of tree) {
      keys.add(keyFor("region", region.id));
      for (const country of region.countries) {
        keys.add(keyFor("country", country.id));
        for (const customer of country.customers) {
          keys.add(keyFor("customer", customer.id));
          for (const rig of customer.rigs) {
            keys.add(keyFor("rig", rig.id));
          }
        }
        if (country.unassigned_rigs.length > 0) {
          keys.add(unassignedKeyFor(country.id));
          for (const rig of country.unassigned_rigs) {
            keys.add(keyFor("rig", rig.id));
          }
        }
      }
    }
    setExpanded(keys);
  };

  const totalCount = tree.reduce(
    (total, region) => total + region.activity_count,
    0,
  );

  const isSelected = (level: SelectionLevel, id: number) =>
    selection.level === level && selection.id === id;

  const renderProject = (project: TreeProject, path: string[]) => {
    const selected = isSelected("project", project.id);
    return (
      <button
        type="button"
        key={`project-${project.id}`}
        className={`tree-row tree-level-project ${selected ? "selected" : ""}`}
        onClick={() =>
          onSelect({
            level: "project",
            id: project.id,
            label: project.name,
            path: [...path, project.name],
          })
        }
      >
        <span className="tree-indent" />
        <span className="tree-icon tree-icon-project">
          <LevelIcon level="project" />
        </span>
        <span className="tree-label">{project.name}</span>
        <span className="tree-count">{project.activity_count}</span>
      </button>
    );
  };

  const renderRig = (rig: TreeRig, path: string[]) => {
    const key = keyFor("rig", rig.id);
    const isOpen = expanded.has(key);
    const selected = isSelected("rig", rig.id);
    return (
      <div key={`rig-${rig.id}`} className="tree-branch">
        <div
          className={`tree-row tree-level-rig ${selected ? "selected" : ""}`}
          role="button"
          tabIndex={0}
          onClick={() =>
            onSelect({
              level: "rig",
              id: rig.id,
              label: rig.name,
              path: [...path, rig.name],
            })
          }
          onKeyDown={(event) => {
            if (event.key === "Enter" || event.key === " ") {
              event.preventDefault();
              onSelect({
                level: "rig",
                id: rig.id,
                label: rig.name,
                path: [...path, rig.name],
              });
            }
          }}
        >
          <button
            type="button"
            className={`tree-caret ${isOpen ? "open" : ""}`}
            aria-label={`${isOpen ? "Collapse" : "Expand"} rig`}
            onClick={(event) => {
              event.stopPropagation();
              toggle("rig", rig.id);
            }}
          >
            {isOpen ? <ChevronDownIcon /> : <ChevronRightIcon />}
          </button>
          <span className="tree-icon tree-icon-rig">
            <LevelIcon level="rig" />
          </span>
          <span className="tree-label">{rig.name}</span>
          {isPlaceholderRig(rig) && <PlaceholderTag />}
          <span className="tree-count">{rig.activity_count}</span>
        </div>
        {isOpen &&
          rig.projects.map((project) =>
            renderProject(project, [...path, rig.name]),
          )}
      </div>
    );
  };

  const renderCustomer = (customer: TreeCustomer, path: string[]) => {
    const key = keyFor("customer", customer.id);
    const isOpen = expanded.has(key);
    const selected = isSelected("customer", customer.id);
    return (
      <div key={`customer-${customer.id}`} className="tree-branch">
        <div
          className={`tree-row tree-level-customer ${selected ? "selected" : ""}`}
          role="button"
          tabIndex={0}
          onClick={() =>
            onSelect({
              level: "customer",
              id: customer.id,
              label: customer.name,
              path: [...path, customer.name],
            })
          }
          onKeyDown={(event) => {
            if (event.key === "Enter" || event.key === " ") {
              event.preventDefault();
              onSelect({
                level: "customer",
                id: customer.id,
                label: customer.name,
                path: [...path, customer.name],
              });
            }
          }}
        >
          <button
            type="button"
            className={`tree-caret ${isOpen ? "open" : ""}`}
            aria-label={`${isOpen ? "Collapse" : "Expand"} customer`}
            onClick={(event) => {
              event.stopPropagation();
              toggle("customer", customer.id);
            }}
          >
            {isOpen ? <ChevronDownIcon /> : <ChevronRightIcon />}
          </button>
          <span className="tree-icon tree-icon-customer">
            <LevelIcon level="customer" />
          </span>
          <span className="tree-label">{customer.name}</span>
          <span className="tree-count">{customer.activity_count}</span>
        </div>
        {isOpen &&
          customer.rigs.map((rig) =>
            renderRig(rig, [...path, customer.name]),
          )}
      </div>
    );
  };

  const renderUnassignedGroup = (country: TreeCountry, path: string[]) => {
    const key = unassignedKeyFor(country.id);
    const isOpen = expanded.has(key);
    const rigCount = country.unassigned_rigs.length;
    return (
      <div key={key} className="tree-branch">
        <div
          className="tree-row tree-level-customer"
          role="button"
          tabIndex={0}
          aria-expanded={isOpen}
          onClick={() => toggleKey(key)}
          onKeyDown={(event) => {
            if (event.key === "Enter" || event.key === " ") {
              event.preventDefault();
              toggleKey(key);
            }
          }}
        >
          <button
            type="button"
            className={`tree-caret ${isOpen ? "open" : ""}`}
            aria-label={`${isOpen ? "Collapse" : "Expand"} unassigned rigs`}
            onClick={(event) => {
              event.stopPropagation();
              toggleKey(key);
            }}
          >
            {isOpen ? <ChevronDownIcon /> : <ChevronRightIcon />}
          </button>
          <span className="tree-icon tree-icon-customer">
            <LevelIcon level="customer" />
          </span>
          <span className="tree-label">{UNASSIGNED_LABEL}</span>
          <span
            className="tree-count"
            title={`${rigCount} unassigned rig${rigCount === 1 ? "" : "s"}`}
          >
            {rigCount}
          </span>
        </div>
        {isOpen &&
          country.unassigned_rigs.map((rig) =>
            renderRig(rig, [...path, UNASSIGNED_LABEL]),
          )}
      </div>
    );
  };

  const renderCountry = (country: TreeCountry, path: string[]) => {
    const key = keyFor("country", country.id);
    const isOpen = expanded.has(key);
    const selected = isSelected("country", country.id);
    return (
      <div key={`country-${country.id}`} className="tree-branch">
        <div
          className={`tree-row tree-level-country ${selected ? "selected" : ""}`}
          role="button"
          tabIndex={0}
          onClick={() =>
            onSelect({
              level: "country",
              id: country.id,
              label: country.name,
              path: [...path, country.name],
            })
          }
          onKeyDown={(event) => {
            if (event.key === "Enter" || event.key === " ") {
              event.preventDefault();
              onSelect({
                level: "country",
                id: country.id,
                label: country.name,
                path: [...path, country.name],
              });
            }
          }}
        >
          <button
            type="button"
            className={`tree-caret ${isOpen ? "open" : ""}`}
            aria-label={`${isOpen ? "Collapse" : "Expand"} country`}
            onClick={(event) => {
              event.stopPropagation();
              toggle("country", country.id);
            }}
          >
            {isOpen ? <ChevronDownIcon /> : <ChevronRightIcon />}
          </button>
          <span className="tree-icon tree-icon-country">
            <LevelIcon level="country" />
          </span>
          <span className="tree-label">{country.name}</span>
          <span className="tree-count">{country.activity_count}</span>
        </div>
        {isOpen &&
          country.customers.map((customer) =>
            renderCustomer(customer, [...path, country.name]),
          )}
        {isOpen &&
          country.unassigned_rigs.length > 0 &&
          renderUnassignedGroup(country, [...path, country.name])}
      </div>
    );
  };

  return (
    <>
      <div
        className={`sidebar-overlay ${open ? "open" : ""}`}
        onClick={onClose}
        aria-hidden="true"
      />
      <aside className={`sidebar ${open ? "open" : ""}`}>
        <div className="sidebar-head">
          <div>
            <span className="eyebrow">Global hierarchy</span>
            <h2>Asset navigation</h2>
          </div>
          <button
            type="button"
            className="icon-button sidebar-close"
            aria-label="Close navigation"
            onClick={onClose}
          >
            <CloseIcon width={18} height={18} />
          </button>
        </div>

        <div className="tree-actions">
          <span>Region → Country → Customer → Rig → Project</span>
          <div>
            <button type="button" onClick={expandAll}>
              Expand all
            </button>
            <button type="button" onClick={() => setExpanded(new Set())}>
              Collapse
            </button>
          </div>
        </div>

        <div className="tree-scroll">
          <button
            type="button"
            className={`tree-row tree-all ${selection.level === "all" ? "selected" : ""}`}
            onClick={() =>
              onSelect({
                level: "all",
                id: null,
                label: "All regions",
                path: ["Global"],
              })
            }
          >
            <span className="tree-icon tree-icon-all">
              <GlobeIcon width={16} height={16} />
            </span>
            <span className="tree-label">All regions</span>
            <span className="tree-count">{totalCount}</span>
          </button>

          {tree.map((region) => {
            const key = keyFor("region", region.id);
            const isOpen = expanded.has(key);
            const selected = isSelected("region", region.id);
            return (
              <div key={`region-${region.id}`} className="tree-branch">
                <div
                  className={`tree-row tree-level-region ${selected ? "selected" : ""}`}
                  role="button"
                  tabIndex={0}
                  onClick={() =>
                    onSelect({
                      level: "region",
                      id: region.id,
                      label: region.name,
                      path: ["Global", region.name],
                    })
                  }
                  onKeyDown={(event) => {
                    if (event.key === "Enter" || event.key === " ") {
                      event.preventDefault();
                      onSelect({
                        level: "region",
                        id: region.id,
                        label: region.name,
                        path: ["Global", region.name],
                      });
                    }
                  }}
                >
                  <button
                    type="button"
                    className={`tree-caret ${isOpen ? "open" : ""}`}
                    aria-label={`${isOpen ? "Collapse" : "Expand"} region`}
                    onClick={(event) => {
                      event.stopPropagation();
                      toggle("region", region.id);
                    }}
                  >
                    {isOpen ? <ChevronDownIcon /> : <ChevronRightIcon />}
                  </button>
                  <span className="tree-icon tree-icon-region">
                    <LevelIcon level="region" />
                  </span>
                  <span className="tree-label">{region.name}</span>
                  <span className="tree-count">{region.activity_count}</span>
                </div>
                {isOpen &&
                  region.countries.map((country) =>
                    renderCountry(country, ["Global", region.name]),
                  )}
              </div>
            );
          })}
        </div>

        <div className="sidebar-foot">
          <div className="integration-card">
            <span className="integration-dot" />
            <div>
              <strong>ADI integration prepared</strong>
              <span>Queue + source fields ready · not connected</span>
            </div>
          </div>
          <div className="sidebar-note">
            GADA is an independent multi-user web application. ADI never
            overwrites locally verified fields.
          </div>
        </div>
      </aside>
    </>
  );
}
