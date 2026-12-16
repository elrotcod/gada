import { BuildingIcon, MenuIcon, PaletteIcon, PlusIcon } from "./icons";

interface HeaderProps {
  onNewActivity: () => void;
  onManageCompanies: () => void;
  onManageMasterData: () => void;
  onToggleSidebar: () => void;
}

export function Header({
  onNewActivity,
  onManageCompanies,
  onManageMasterData,
  onToggleSidebar,
}: HeaderProps) {
  return (
    <header className="app-header">
      <div className="header-left">
        <button
          type="button"
          className="icon-button header-menu"
          aria-label="Open navigation"
          onClick={onToggleSidebar}
        >
          <MenuIcon width={20} height={20} />
        </button>
        <div className="brand">
          <div className="brand-mark" aria-hidden="true">
            <span className="brand-bar brand-bar-1" />
            <span className="brand-bar brand-bar-2" />
            <span className="brand-bar brand-bar-3" />
          </div>
          <div className="brand-copy">
            <strong>Global Aurvin Drilling Activity</strong>
            <span>Activity window planning · GADA</span>
          </div>
        </div>
      </div>

      <div className="header-right">
        <span className="workspace-pill">
          <span className="workspace-dot" />
          Local workspace
        </span>
        <button
          type="button"
          className="button button-ghost-light header-company-button"
          onClick={onManageMasterData}
        >
          <BuildingIcon width={17} height={17} />
          <span>Master data</span>
        </button>
        <button
          type="button"
          className="button button-ghost-light header-company-button"
          onClick={onManageCompanies}
        >
          <PaletteIcon width={17} height={17} />
          <span>Companies</span>
        </button>
        <button
          type="button"
          className="button button-gold"
          onClick={onNewActivity}
        >
          <PlusIcon width={17} height={17} />
          <span>New activity</span>
        </button>
      </div>
    </header>
  );
}
