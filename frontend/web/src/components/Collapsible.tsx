import { useEffect, useState, type ReactNode } from "react";
import { Icon } from "./Icon";

type Props = {
  /** Always visible: what the hidden part is about (a title, key values, a count). */
  head: ReactNode;
  /** The detailed part (usually a chart): only rendered while open. */
  children: ReactNode;
  defaultOpen?: boolean;
  /** Open or close from outside ("Open all"); `at` changes with every click so the same value applies again. */
  force?: { open: boolean; at: number };
  label: string;           // what is hidden, for the toggle's name: "Show <label>" / "Hide <label>"
  className?: string;
};

/** Click to expand: the detailed charts stay closed until asked for. The whole head toggles; the
 * pill at its end ("Show" / "Hide" with a chevron, ink when open) is the keyboard and screen-reader control. */
export function Collapsible({ head, children, defaultOpen = false, force, label, className = "" }: Props) {
  const [isOpen, setOpen] = useState(force?.open ?? defaultOpen);
  useEffect(() => { if (force) setOpen(force.open); }, [force?.at]);   // only when "Open all" is clicked
  return (
    <div className={`collapsible ${isOpen ? "is-open" : ""} ${className}`}>
      <div className="collapsible-head" onClick={() => setOpen((o) => !o)}>
        <div className="collapsible-title">{head}</div>
        <button type="button" className="collapsible-toggle" aria-expanded={isOpen}
          aria-label={`${isOpen ? "Hide" : "Show"} ${label}`} title={`${isOpen ? "Hide" : "Show"} ${label}`}>
          <span>{isOpen ? "Hide" : "Show"}</span>
          <Icon name="chevron" size={14} className="collapsible-chevron" />
        </button>
      </div>
      {isOpen && <div className="collapsible-body">{children}</div>}
    </div>
  );
}
