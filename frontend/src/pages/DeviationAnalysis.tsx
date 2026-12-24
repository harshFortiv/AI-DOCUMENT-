import { useEffect, useState } from 'react';
import { api } from '../lib/api';
import DeviationResults from '../components/DeviationResults';

type Document = { id: string; filename: string; document_type: string };

export default function DeviationAnalysis() {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [selected, setSelected] = useState('');
  const [deviations, setDeviations] = useState<any[]>([]);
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
    void api(`/validation/${selected}/deviations`)
      .then(setDeviations)
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : 'Unable to load deviations.'));
  }, [selected]);

  return (
    <>
      <div className="page-intro">
        <div>
          <p className="eyebrow">CONTRACTUAL ANALYSIS</p>
          <h1>Deviation analysis</h1>
          <p>Compare extracted clauses with the active approved template.</p>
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
      <section className="panel">
        <DeviationResults deviations={deviations} />
      </section>
    </>
  );
}
