type Finding = {
  field_name?: string;
  field_key?: string;
  clause_name?: string;
  validation_status: string;
  severity: string;
  source_page?: number | null;
  explanation?: string;
  expected_requirement?: string;
  actual_value?: unknown;
  confidence?: number;
};

type ValidationSummary = {
  overall_status?: string;
  passed_checks?: Finding[];
  failed_checks?: Finding[];
  missing_fields?: Finding[];
  needs_review?: Finding[];
  clause_deviations?: Finding[];
  review_required?: boolean;
  findings?: Finding[];
};

type Props = {
  validation: ValidationSummary;
};

function label(finding: Finding) {
  const raw = (
    finding.clause_name
    || finding.field_name
    || finding.field_key
    || 'Validation check'
  );
  return raw
    .replaceAll('_', ' ')
    .replace(/\b\w/g, (character) => character.toUpperCase());
}

function FindingRow({ finding }: { finding: Finding }) {
  const actual = finding.actual_value === undefined
    || finding.actual_value === null
    || finding.actual_value === ''
    ? 'Missing'
    : typeof finding.actual_value === 'object'
      ? JSON.stringify(finding.actual_value)
      : String(finding.actual_value);

  return (
    <article className="validation-finding">
      <div>
        <b>{label(finding)}</b>
        <span className={`severity ${finding.severity}`}>
          {finding.severity}
        </span>
      </div>
      <p>{finding.explanation || 'Validation result requires review.'}</p>
      {finding.expected_requirement && (
        <small>Expected: {finding.expected_requirement}</small>
      )}
      <small>Actual: {actual}</small>
      {finding.confidence !== undefined && (
        <small>Extraction confidence: {Math.round(finding.confidence * 100)}%</small>
      )}
      <small>
        {finding.validation_status.replaceAll('_', ' ')}
        {finding.source_page ? ` · Source page ${finding.source_page}` : ''}
      </small>
    </article>
  );
}

export default function ValidationResults({ validation }: Props) {
  const status = validation.overall_status || 'INCOMPLETE';
  const passedChecks = validation.passed_checks || [];
  const failedChecks = validation.failed_checks || [];
  const missingFields = validation.missing_fields || [];
  const needsReview = validation.needs_review || [];
  const clauseDeviations = validation.clause_deviations || [];
  const findings = validation.findings || [];
  const reviewRequired = validation.review_required ?? status !== 'PASSED';

  return (
    <section className="panel validation-panel">
      <div className="panel-head">
        <div>
          <p className="eyebrow">TEMPLATE VALIDATION</p>
          <h3>Validation results</h3>
        </div>
        <span className={`validation-status ${status.toLowerCase()}`}>
          {status.replaceAll('_', ' ')}
        </span>
      </div>

      <div className="validation-stats">
        <div><b>{passedChecks.length}</b><span>Passed checks</span></div>
        <div><b>{failedChecks.length}</b><span>Failed checks</span></div>
        <div><b>{missingFields.length}</b><span>Missing fields</span></div>
        <div><b>{needsReview.length}</b><span>Needs review</span></div>
        <div><b>{clauseDeviations.length}</b><span>Clause deviations</span></div>
      </div>

      {reviewRequired && (
        <p className="review-required">
          Human legal review is required before approval.
        </p>
      )}

      {!findings.length ? (
        <div className="empty preview-empty">
          <b>No validation findings</b>
          <span>The document passed the active template.</span>
        </div>
      ) : (
        <div className="validation-findings">
          {findings.map((finding, index) => (
            <FindingRow finding={finding} key={`${label(finding)}-${index}`} />
          ))}
        </div>
      )}
    </section>
  );
}
