function AiLoadingBanner({
  title = "Processing with local AI...",
  description = "This runs locally on your machine and may take a minute. Please keep this tab open and avoid submitting again.",
}) {
  return (
    <div className="ai-loading-banner" role="status" aria-live="polite">
      <div className="spinner" aria-hidden="true" />
      <div>
        <div className="ai-loading-title">{title}</div>
        <div className="ai-loading-desc">{description}</div>
      </div>
    </div>
  );
}

export default AiLoadingBanner;
