type Props = {
  status: string;
  progress?: number;
  category?: string;
  error?: string;
};

export default function ProcessingStatus({
  status,
  progress = 0,
  category,
  error,
}: Props) {
  const label = status.replaceAll('_', ' ');
  const percent = Math.max(0, Math.min(100, progress));

  return (
    <section className="processing-status">
      <div className="processing-status-head">
        <div>
          <p className="eyebrow">PROCESSING STATUS</p>
          <b>{label}</b>
        </div>
        {category && <span className="category-pill">{category.replaceAll('_', ' ')}</span>}
      </div>
      <div className="progress-track">
        <div
          className={`progress-value ${status}`}
          style={{ width: `${percent}%` }}
        />
      </div>
      <small>{percent}% complete</small>
      {error && <p className="error">{error}</p>}
    </section>
  );
}
