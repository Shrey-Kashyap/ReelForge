import React from "react";
export function Field({
  label,
  value,
  set,
  options,
  type = "text",
}: {
  label: string;
  value: string | number;
  set: (v: string) => void;
  options?: readonly string[];
  type?: string;
}) {
  return (
    <label>
      {label}
      {options ? (
        <select value={value} onChange={(e) => set(e.target.value)}>
          {options.map((o) => (
            <option key={o}>{o}</option>
          ))}
        </select>
      ) : (
        <input
          type={type}
          value={value}
          onChange={(e) => set(e.target.value)}
        />
      )}
    </label>
  );
}
