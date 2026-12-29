export function Numeric({
  label,
  value,
  change,
  min,
  max,
  step = 1,
}: {
  label: string;
  value: number;
  change: (value: number) => void;
  min: number;
  max: number;
  step?: number | "any";
}) {
  return (
    <label>
      {label}
      <input
        type="number"
        required
        min={min}
        max={max}
        step={step}
        value={Number.isNaN(value) ? "" : value}
        onChange={(event) => change(event.target.valueAsNumber)}
      />
    </label>
  );
}
