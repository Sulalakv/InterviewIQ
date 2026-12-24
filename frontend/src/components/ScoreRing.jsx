function ScoreRing({
  value,
  max = 100,
  size = 132,
  strokeWidth = 11,
  label = null,
  suffix = "%",
  color = "var(--iq-primary)",
  trackColor = "#e5ece9",
}) {
  const numericValue =
    typeof value === "number" && Number.isFinite(value)
      ? Math.max(0, Math.min(max, value))
      : null;

  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const fraction = numericValue !== null ? numericValue / max : 0;
  const strokeDashoffset = circumference * (1 - fraction);
  const center = size / 2;
  const fontSize = Math.round(size * 0.22);

  return (
    <div
      className="score-ring-wrap"
      style={{ width: size, height: size }}
      role="img"
      aria-label={
        numericValue !== null
          ? `${numericValue}${suffix}${label ? ` ${label}` : ""}`
          : label || "Not scored"
      }
    >
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
        <circle
          cx={center}
          cy={center}
          r={radius}
          fill="none"
          stroke={trackColor}
          strokeWidth={strokeWidth}
        />
        {numericValue !== null && (
          <circle
            cx={center}
            cy={center}
            r={radius}
            fill="none"
            stroke={color}
            strokeWidth={strokeWidth}
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={strokeDashoffset}
            transform={`rotate(-90 ${center} ${center})`}
          />
        )}
      </svg>

      <div className="score-ring-center">
        <span className="score-ring-value" style={{ fontSize }}>
          {numericValue !== null ? `${numericValue}${suffix}` : "—"}
        </span>
        {label && <span className="score-ring-caption">{label}</span>}
      </div>
    </div>
  );
}

export default ScoreRing;
