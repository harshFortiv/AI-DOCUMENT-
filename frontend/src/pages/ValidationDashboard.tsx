import { useEffect, useState } from 'react';
import { api } from '../lib/api';
import ValidationResults from '../components/ValidationResults';

type Document = { id: string; filename: string; document_type: string };

export default function ValidationDashboard() {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [selected, setSelected] = useState('');
  const [report, setReport] = useState<any>(null);
  const [findings, setFindings] = useState<any[]>([]);
  const [error, setError] = useState('');

  useEffect(() => {
    void api('/documents')
      .then((rows: Document[]) => {
        setDocuments(rows);
        if (rows[0]) setSelected(rows[0].id);
      })
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : 'Unable to load documents.'));
  }, []);

  useEffect(() => {
    if (!selected) return;
    void Promise.all([
      api(`/validation/${selected}`),
      api(`/validation/${selected}/findings`),
    ])
      .then(([nextReport, nextFindings]) => {
        setReport(nextReport);
        setFindings(nextFindings);
        setError('');
      })
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : 'Unable to load validation.'));
  }, [selected]);

  return (
    <>
      <div className="page-intro">
        <div>
          <p className="eyebrow">TEMPLATE VALIDATION</p>
          <h1>Validation dashboard</h1>
          <p>Review completeness, field checks and required clause validation.</p>
        </div>
      </div>
      {error && <p className="error">{error}</p>}
      <section className="panel">
        <label>
          Document
          <select value={selected} onChange={(event) => setSelected(event.target.value)}>
            {documents.map((document) => (
              <option key={document.id} value={document.id}>
                {document.filename} · {document.document_type.replaceAll('_', ' ')}
              </option>
            ))}
          </select>
        </label>
      </section>
      {report && (
        <ValidationResults validation={{
          ...report.summary,
          overall_status: report.overall_status,
          findings,
          passed_checks: findings.filter(
            (finding) => finding.validation_status === 'PASSED'
          ),
          failed_checks: findings.filter(
            (finding) => finding.validation_status === 'FAILED'
          ),
          missing_fields: findings.filter(
            (finding) => finding.validation_status === 'INCOMPLETE'
          ),
          needs_review: findings.filter(
            (finding) => finding.validation_status === 'NEEDS_REVIEW'
          ),
          clause_deviations: findings.filter(
            (finding) => finding.clause_name
              && finding.validation_status !== 'PASSED'
          ),
          review_required: report.overall_status !== 'PASSED',
        }} />
      )}
    </>
  );
}
