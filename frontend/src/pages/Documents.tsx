import { useEffect, useState, type FormEvent } from 'react';
import {
  FileText,
  RefreshCw,
  UploadCloud,
} from 'lucide-react';
import { api } from '../lib/api';
import DocumentPreview from '../components/DocumentPreview';
import ProcessingStatus from '../components/ProcessingStatus';
import ValidationResults from '../components/ValidationResults';
import { DocTable, type DocumentRecord } from './Dashboard';
import '../processing.css';

type UploadResult = {
  id: string;
  filename: string;
  document_type: string;
  classification_confidence: number;
  classification_method: string;
  extraction_method: string;
  status: string;
  processing_progress: number;
  fields: Record<string, {
    field_name: string;
    value: unknown;
    confidence: number;
    source_page: number;
    verification_status: string;
  }>;
  findings: Array<{ code: string; message: string }>;
  validation: ValidationSummary;
};

type ValidationFinding = {
  field_name?: string;
  field_key?: string;
  clause_name?: string;
  validation_status: string;
  severity: string;
  source_page?: number | null;
  explanation?: string;
};

type ValidationSummary = {
  overall_status?: string;
  passed_checks?: ValidationFinding[];
  failed_checks?: ValidationFinding[];
  missing_fields?: ValidationFinding[];
  needs_review?: ValidationFinding[];
  clause_deviations?: ValidationFinding[];
  review_required?: boolean;
  findings?: ValidationFinding[];
};

type DocumentDetails = {
  document: DocumentRecord;
  fields: Array<{
    field_key: string;
    field_value: unknown;
    confidence: number;
    source_page: number | null;
    verification_status: string;
  }>;
  validation?: ValidationSummary;
};

export default function Documents() {
  const [docs, setDocs] = useState<DocumentRecord[]>([]);
  const [file, setFile] = useState<File | null>(null);
  const [property, setProperty] = useState('');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [progress, setProgress] = useState(0);
  const [uploadResult, setUploadResult] = useState<UploadResult | null>(null);
  const [details, setDetails] = useState<DocumentDetails | null>(null);

  async function load() {
    try {
      setDocs(await api('/documents'));
      setError('');
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : 'Unable to load documents.');
    }
  }

  useEffect(() => {
    void load();
  }, []);

  async function upload(event: FormEvent) {
    event.preventDefault();
    if (!file) return;

    setBusy(true);
    setError('');
    setMessage('');
    setProgress(10);
    setUploadResult(null);
    setDetails(null);

    const body = new FormData();
    body.append('file', file);
    body.append('property_ref', property);

    try {
      const result = await api('/documents', { method: 'POST', body }) as UploadResult;
      setUploadResult(result);
      setProgress(result.processing_progress);
      setMessage(
        `${result.filename} processed as ${result.document_type.replaceAll('_', ' ')} `
        + `with ${result.findings.length} finding(s).`,
      );
      setFile(null);
      const input = document.getElementById('file') as HTMLInputElement | null;
      if (input) input.value = '';
      await load();
    } catch (reason: unknown) {
      setProgress(100);
      setError(reason instanceof Error ? reason.message : 'Document processing failed.');
    } finally {
      setBusy(false);
    }
  }

  async function previewDocument(document: DocumentRecord) {
    setError('');
    try {
      setDetails(await api(`/documents/${document.id}`));
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : 'Unable to load document details.');
    }
  }

  return (
    <>
      <div className="page-intro">
        <div>
          <p className="eyebrow">DOCUMENT REGISTER</p>
          <h1>Documents</h1>
          <p>Upload, classify and validate property documentation.</p>
        </div>
        <span className="count-pill">{docs.length} records</span>
      </div>

      <section className="upload-panel">
        <div className="upload-copy">
          <div className="upload-icon"><UploadCloud size={25} /></div>
          <h3>Upload a document</h3>
          <p>PDF, DOCX, TXT or CSV · Up to 20 MB</p>
          <small>Scanned PDFs are processed with OCR when text is unavailable.</small>
        </div>
        <form onSubmit={upload} className="upload-form">
          <label>
            Property / unit reference
            <input
              value={property}
              onChange={(event) => setProperty(event.target.value)}
              placeholder="e.g. SKY-TOWER-A-1204"
            />
          </label>
          <label className="file-input">
            Choose document
            <input
              id="file"
              type="file"
              accept=".pdf,.docx,.txt,.csv"
              onChange={(event) => setFile(event.target.files?.[0] || null)}
            />
          </label>
          <button className="primary" disabled={!file || busy}>
            {busy
              ? <><RefreshCw className="spin" size={16} /> Processing…</>
              : <><UploadCloud size={16} /> Upload & analyse</>}
          </button>
        </form>
        {message && <p className="success">{message}</p>}
        {error && <p className="error">{error}</p>}
      </section>

      {busy && (
        <ProcessingStatus
          status="processing"
          progress={progress}
          category={uploadResult?.document_type}
        />
      )}

      {uploadResult && (
        <>
          <ProcessingStatus
            status={uploadResult.status}
            progress={uploadResult.processing_progress}
            category={uploadResult.document_type}
          />
          <section className="panel preview-panel">
            <div className="panel-head">
              <div>
                <p className="eyebrow">EXTRACTED INFORMATION</p>
                <h3>{uploadResult.filename}</h3>
              </div>
              <span className="count-pill">
                {Math.round(uploadResult.classification_confidence * 100)}% category confidence
              </span>
            </div>
            <DocumentPreview fields={uploadResult.fields} />
          </section>
          <ValidationResults validation={uploadResult.validation} />
        </>
      )}

      {details && (
        <section className="panel preview-panel">
          <div className="panel-head">
            <div>
              <p className="eyebrow">DOCUMENT DETAILS</p>
              <h3>{details.document.filename}</h3>
            </div>
          </div>
          <DocumentPreview fields={details.fields} />
          {details.document.validation_summary && (
            <ValidationResults validation={details.document.validation_summary} />
          )}
        </section>
      )}

      <section className="panel">
        <div className="panel-head">
          <div>
            <p className="eyebrow">ALL RECORDS</p>
            <h3>Document register</h3>
          </div>
          <button className="icon-button" onClick={load}>
            <RefreshCw size={16} />
          </button>
        </div>
        <DocTable docs={docs} onPreview={previewDocument} />
      </section>
    </>
  );
}
