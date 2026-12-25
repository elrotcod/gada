interface PlaceholderTagProps {
  label?: string;
  title?: string;
}

/**
 * Explicit textual marker for non-operational placeholder masters so they
 * cannot be mistaken for real companies, service types, rigs or customers.
 */
export function PlaceholderTag({
  label = "Placeholder",
  title = "Non-operational placeholder — not a real master record",
}: PlaceholderTagProps) {
  return (
    <span className="placeholder-tag" title={title}>
      {label}
    </span>
  );
}
