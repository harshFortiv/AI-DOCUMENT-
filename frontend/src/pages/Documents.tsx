import { useEffect, useState, type FormEvent } from 'react';
import {
  FileText,
  RefreshCw,
  UploadCloud,
} from 'lucide-react';
import { api, apiBlob } from '../lib/api';
import DocumentPreview from '../components/DocumentPreview';
import DocumentViewer from '../components/DocumentViewer';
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

type DocumentPreviewResult = {
  kind: 'pdf' | 'docx' | 'xlsx' | 'pptx' | 'txt' | 'unsupported';
  url?: string;
  page_count?: number;
  sheet_count?: number;
  slide_count?: number;
  message?: string;
  text?: string;
  blocks?: Array<{
    type: 'heading' | 'paragraph' | 'table';
    level?: number;
    runs?: Array<{ text: string; bold?: boolean; italic?: boolean }>;
    rows?: string[][];
  }>;
  sheets?: Array<{ name: string; rows: string[][] }>;
  slides?: Array<{ number: number; text: string[] }>;
};

export default function Documents({ canApprove = false }: { canApprove?: boolean }) {
  const [docs, setDocs] = useState<DocumentRecord[]>([]);
  const [file, setFile] = useState<File | null>(null);
  const [property, setProperty] = useState('');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [progress, setProgress] = useState(0);
  const [uploadResult, setUploadResult] = useState<UploadResult | null>(null);
  const [details, setDetails] = useState<DocumentDetails | null>(null);
  const [preview, setPreview] = useState<DocumentPreviewResult | null>(null);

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

  async function viewDocument(document: DocumentRecord) {
    setError('');
    try {
      const [documentDetails, previewResult] = await Promise.all([
        api(`/documents/${document.id}`),
        api(`/documents/${document.id}/preview`),
      ]);
      setDetails(documentDetails as DocumentDetails);
      setPreview(previewResult as DocumentPreviewResult);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : 'Unable to load document details.');
    }
  }

  async function downloadDocument(document: DocumentRecord) {
    setError('');
    try {
      const result = await apiBlob(`/documents/${document.id}/download`);
      const url = URL.createObjectURL(result.blob);
      const link = window.document.createElement('a');
      link.href = url;
      link.download = result.filename;
      link.click();
      URL.revokeObjectURL(url);
      setMessage(`${document.filename} downloaded.`);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : 'Unable to download document.');
    }
  }

  async function deleteDocument(document: DocumentRecord) {
    if (!window.confirm(`Delete "${document.filename}"? This action cannot be undone.`)) {
      return;
    }

    setError('');
    try {
      await api(`/documents/${document.id}`, { method: 'DELETE' });
      setDocs((current) => current.filter((item) => item.id !== document.id));
      if (details?.document.id === document.id) {
        setDetails(null);
        setPreview(null);
      }
      setMessage(`${document.filename} deleted.`);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : 'Unable to delete document.');
    }
  }

  function updateApproval(document: DocumentRecord, updated: DocumentRecord) {
    setDocs((current) => current.map((item) =>
      item.id === document.id ? { ...item, ...updated } : item
    ));
    if (details?.document.id === document.id) {
      setDetails({
        ...details,
        document: { ...details.document, ...updated },
      });
    }
  }

  async function approveDocument(document: DocumentRecord) {
    if (!window.confirm(`Approve "${document.filename}"?`)) return;

    setError('');
    try {
      const response = await api(`/documents/${document.id}/approve`, {
        method: 'PATCH',
      });
      updateApproval(document, response.document as DocumentRecord);
      setMessage(`${document.filename} approved.`);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : 'Unable to approve document.');
    }
  }

  async function rejectDocument(document: DocumentRecord) {
    if (!window.confirm(`Reject "${document.filename}"?`)) return;

    const reason = window.prompt('Enter the required rejection reason:');
    if (reason === null) return;
    if (!reason.trim()) {
      setError('A rejection reason is required.');
      return;
    }

    setError('');
    try {
      const response = await api(`/documents/${document.id}/reject`, {
        method: 'PATCH',
        body: JSON.stringify({ reason: reason.trim() }),
      });
      updateApproval(document, response.document as DocumentRecord);
      setMessage(`${document.filename} rejected.`);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : 'Unable to reject document.');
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
          <p>PDF, DOCX, TXT, CSV, XLSX or PPTX · Up to 20 MB</p>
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
              accept=".pdf,.docx,.txt,.csv,.xlsx,.pptx"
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
        <DocTable
          docs={docs}
          onView={viewDocument}
          onApprove={canApprove ? approveDocument : undefined}
          onReject={canApprove ? rejectDocument : undefined}
          onDownload={downloadDocument}
          onDelete={deleteDocument}
        />
      </section>

      {details && preview && (
        <DocumentViewer
          details={details}
          preview={preview}
          onClose={() => {
            setDetails(null);
            setPreview(null);
          }}
          onDownload={() => void downloadDocument(details.document)}
          onDelete={() => void deleteDocument(details.document)}
        />
      )}
    </>
  );
}
