type Deviation = {
  id?: string;
  field_or_clause_name: string;
  original_clause?: string;
  actual_clause?: string;
  difference_description: string;
  deviation_category: string;
  severity: string;
  confidence_score: number;
  source_page?: number | null;
  recommended_review_action: string;
};

export default function DeviationResults({ deviations }: { deviations: Deviation[] }) {
  if (!deviations.length) {
    return (
      <div className="empty preview-empty">
        <b>No contractual deviations detected</b>
        <span>The current document matched the active template clauses.</span>
      </div>
    );
  }

  return (
    <div className="deviation-list">
      {deviations.map((deviation, index) => (
        <article className="deviation-card" key={deviation.id || index}>
          <div className="deviation-card-head">
            <div>
              <p className="eyebrow">{deviation.deviation_category.replaceAll('_', ' ')}</p>
              <h3>{deviation.field_or_clause_name.replaceAll('_', ' ')}</h3>
            </div>
            <span className={`severity ${deviation.severity.toLowerCase()}`}>
              {deviation.severity}
            </span>
          </div>
          <p>{deviation.difference_description}</p>
          <div className="clause-comparison">
            <div>
              <small>Original clause</small>
              <b>{deviation.original_clause || 'Not specified'}</b>
            </div>
            <div>
              <small>Actual clause</small>
              <b>{deviation.actual_clause || 'Not detected'}</b>
            </div>
          </div>
          <div className="deviation-meta">
            <span>{Math.round(deviation.confidence_score * 100)}% confidence</span>
            <span>Source page {deviation.source_page || '—'}</span>
          </div>
          <p className="review-action">{deviation.recommended_review_action}</p>
        </article>
      ))}
    </div>
  );
}
