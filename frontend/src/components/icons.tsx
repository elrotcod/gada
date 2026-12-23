import type { SVGProps } from "react";

type Props = SVGProps<SVGSVGElement>;

function Svg({ children, ...props }: Props) {
  return (
    <svg
      viewBox="0 0 24 24"
      width={18}
      height={18}
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      {...props}
    >
      {children}
    </svg>
  );
}

export function MenuIcon(props: Props) {
  return (
    <Svg {...props}>
      <path d="M4 7h16M4 12h16M4 17h16" />
    </Svg>
  );
}

export function SearchIcon(props: Props) {
  return (
    <Svg {...props}>
      <circle cx="11" cy="11" r="6.5" />
      <path d="m16 16 4 4" />
    </Svg>
  );
}

export function PlusIcon(props: Props) {
  return (
    <Svg {...props}>
      <path d="M12 5v14M5 12h14" />
    </Svg>
  );
}

export function CloseIcon(props: Props) {
  return (
    <Svg {...props}>
      <path d="m6 6 12 12M18 6 6 18" />
    </Svg>
  );
}

export function ChevronRightIcon(props: Props) {
  return (
    <Svg {...props}>
      <path d="m9 6 6 6-6 6" />
    </Svg>
  );
}

export function ChevronDownIcon(props: Props) {
  return (
    <Svg {...props}>
      <path d="m6 9 6 6 6-6" />
    </Svg>
  );
}

export function ZoomInIcon(props: Props) {
  return (
    <Svg {...props}>
      <circle cx="11" cy="11" r="6.5" />
      <path d="m16 16 4 4M8.5 11h5M11 8.5v5" />
    </Svg>
  );
}

export function ZoomOutIcon(props: Props) {
  return (
    <Svg {...props}>
      <circle cx="11" cy="11" r="6.5" />
      <path d="m16 16 4 4M8.5 11h5" />
    </Svg>
  );
}

export function ResetIcon(props: Props) {
  return (
    <Svg {...props}>
      <path d="M4 4v6h6" />
      <path d="M4.6 10a8 8 0 1 1 .6 7" />
    </Svg>
  );
}

export function GlobeIcon(props: Props) {
  return (
    <Svg {...props}>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M3.5 12h17M12 3.5c2.2 2.4 3.3 5.3 3.3 8.5S14.2 18.1 12 20.5c-2.2-2.4-3.3-5.3-3.3-8.5S9.8 5.9 12 3.5Z" />
    </Svg>
  );
}

export function MapPinIcon(props: Props) {
  return (
    <Svg {...props}>
      <path d="M12 21s6-5.2 6-11a6 6 0 1 0-12 0c0 5.8 6 11 6 11Z" />
      <circle cx="12" cy="10" r="2" />
    </Svg>
  );
}

export function BuildingIcon(props: Props) {
  return (
    <Svg {...props}>
      <path d="M4 21h16M6 21V6l7-3v18M18 21V10l-5-2M9 8h1M9 12h1M9 16h1M15 13h1M15 17h1" />
    </Svg>
  );
}

export function RigIcon(props: Props) {
  return (
    <Svg {...props}>
      <path d="M7 21 10 3h1l3 18M6 8h9M5 21h14M12 8l4 13M8 4l8 4" />
    </Svg>
  );
}

export function FolderIcon(props: Props) {
  return (
    <Svg {...props}>
      <path d="M3.5 6.5h6l2 2h9v10a1.5 1.5 0 0 1-1.5 1.5h-14A1.5 1.5 0 0 1 3.5 18.5v-12Z" />
    </Svg>
  );
}

export function CalendarIcon(props: Props) {
  return (
    <Svg {...props}>
      <rect x="3.5" y="5" width="17" height="15.5" rx="2" />
      <path d="M8 3v4M16 3v4M3.5 9.5h17" />
    </Svg>
  );
}

export function SlidersIcon(props: Props) {
  return (
    <Svg {...props}>
      <path d="M4 7h10M18 7h2M4 17h2M10 17h10M14 4v6M6 14v6" />
    </Svg>
  );
}

export function PaletteIcon(props: Props) {
  return (
    <Svg {...props}>
      <path d="M12 3a9 9 0 0 0 0 18h1.5a2 2 0 0 0 1.3-3.5 2 2 0 0 1 1.3-3.5H18A3 3 0 0 0 21 11a9 9 0 0 0-9-8Z" />
      <circle cx="7.5" cy="11" r="1" />
      <circle cx="9.5" cy="7" r="1" />
      <circle cx="14" cy="6.5" r="1" />
      <circle cx="17" cy="9.5" r="1" />
    </Svg>
  );
}

export function EditIcon(props: Props) {
  return (
    <Svg {...props}>
      <path d="M4 20h4L19 9a2.8 2.8 0 0 0-4-4L4 16v4Z" />
      <path d="m13.5 6.5 4 4" />
    </Svg>
  );
}

export function TrashIcon(props: Props) {
  return (
    <Svg {...props}>
      <path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5" />
    </Svg>
  );
}

export function CheckIcon(props: Props) {
  return (
    <Svg {...props}>
      <path d="m5 12 4.5 4.5L19 7" />
    </Svg>
  );
}

export function AlertIcon(props: Props) {
  return (
    <Svg {...props}>
      <path d="M12 3 2.5 20h19L12 3Z" />
      <path d="M12 9v5M12 17.5v.1" />
    </Svg>
  );
}

export function InfoIcon(props: Props) {
  return (
    <Svg {...props}>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M12 11v5M12 8v.1" />
    </Svg>
  );
}

export function LinkIcon(props: Props) {
  return (
    <Svg {...props}>
      <path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1.5 1.5" />
      <path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1.5-1.5" />
    </Svg>
  );
}

export function ChevronsIcon(props: Props) {
  return (
    <Svg {...props}>
      <path d="m7 7 5 5-5 5M13 7l5 5-5 5" />
    </Svg>
  );
}

export function BarsIcon(props: Props) {
  return (
    <Svg {...props}>
      <path d="M4 6h7M9 12h9M4 18h6" />
    </Svg>
  );
}

export function ReportIcon(props: Props) {
  return (
    <Svg {...props}>
      <path d="M6 3h8l4 4v14H6V3Z" />
      <path d="M14 3v4h4M9 12h6M9 16h6" />
    </Svg>
  );
}

export function DownloadIcon(props: Props) {
  return (
    <Svg {...props}>
      <path d="M12 4v11M7.5 11.5 12 16l4.5-4.5M5 20h14" />
    </Svg>
  );
}
