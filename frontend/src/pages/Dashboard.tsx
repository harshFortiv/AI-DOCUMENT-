import { useEffect, useState, type ReactNode } from 'react';
import {
  AlertTriangle,
  ArrowUpRight,
  CheckCircle2,
  Clock,
  Download,
  Eye,
  File,
  FileSpreadsheet,
  FileText,
  Presentation,
  ShieldCheck,
  Trash2,
  XCircle,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { api } from '../lib/api';

export type DocumentRecord = {
  id: string;
  filename: string;
  document_type: string;
  status: string;
  created_at: string;
  property_ref?: string;
  classification_method?: string;
  processing_progress?: number;
  processing_error?: string;
  validation_status?: string;
  validation_summary?: unknown;
  mime_type?: string;
  size_bytes?: number;
  extraction_status?: string;
  approval_status?: 'pending_review' | 'approved' | 'rejected';
  approved_by?: string;
  approved_at?: string;
  rejection_reason?: string;
  reviewed_at?: string;
};

export default function Dashboard() {
  const [docs, setDocs] = useState<DocumentRecord[]>([]);
  const [reviews, setReviews] = useState<unknown[]>([]);
  const [error, setError] = useState('');

  useEffect(() => {
    api('/documents').then(setDocs).catch((reason: unknown) => {
      setError(reason instanceof Error ? reason.message : 'Unable to load documents.');
    });
    api('/reviews').then(setReviews).catch(() => {});
  }, []);

  const count = (status: string) =>
    docs.filter((document) => document.status === status).length;

  return (
    <>
      <section className="welcome">
        <div>
          <p className="eyebrow light">WORKFLOW OVERVIEW</p>
          <h1>Good work starts with<br />documents in order.</h1>
          <p>Track incoming property documents, extraction quality and pending human approvals.</p>
          <Link className="welcome-link" to="/documents">
            Manage documents <ArrowUpRight size={16} />
          </Link>
        </div>
        <div className="welcome-icon"><FileText size={78} /></div>
      </section>
      {error && <p className="error">{error}</p>}
      <div className="stat-grid">
        <Stat icon={<FileText />} label="Total documents" value={docs.length} />
        <Stat icon={<Clock />} label="Awaiting review" value={count('needs_review') + reviews.length} />
        <Stat icon={<CheckCircle2 />} label="Approved" value={count('approved')} />
        <Stat icon={<AlertTriangle />} label="Rejected / changes" value={count('rejected') + count('needs_changes')} />
      </div>
      <section className="panel">
        <div className="panel-head">
          <div>
            <p className="eyebrow">LATEST ACTIVITY</p>
            <h3>Recently processed documents</h3>
          </div>
          <Link to="/documents" className="text-link">
            View all <ArrowUpRight size={15} />
          </Link>
        </div>
        <DocTable docs={docs.slice(0, 6)} />
      </section>
      <section className="notice">
        <ShieldCheck size={20} />
        <div>
          <b>Human-in-the-loop controls are active</b>
          <p>Missing fields, template deviations and low-confidence extraction are routed to authorised reviewers. Documents are never automatically approved.</p>
        </div>
      </section>
    </>
  );
}

function Stat({ icon, label, value }: {
  icon: ReactNode;
  label: string;
  value: number;
}) {
  return (
    <div className="stat-card">
      <div className="stat-icon">{icon}</div>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function FileIcon({ filename }: { filename: string }) {
  const extension = filename.split('.').pop()?.toLowerCase();
  if (extension === 'xlsx' || extension === 'csv') return <FileSpreadsheet size={18} />;
  if (extension === 'pptx') return <Presentation size={18} />;
  if (['pdf', 'docx', 'txt'].includes(extension || '')) return <FileText size={18} />;
  return <File size={18} />;
}

function approvalLabel(status?: DocumentRecord['approval_status']) {
  if (status === 'approved') return 'Approved';
  if (status === 'rejected') return 'Rejected';
  return 'Pending Review';
}

export function DocTable({
  docs,
  onView,
  onApprove,
  onReject,
  onDownload,
  onDelete,
}: {
  docs: DocumentRecord[];
  onView?: (document: DocumentRecord) => void;
  onApprove?: (document: DocumentRecord) => void;
  onReject?: (document: DocumentRecord) => void;
  onDownload?: (document: DocumentRecord) => void;
  onDelete?: (document: DocumentRecord) => void;
}) {
  if (!docs.length) {
    return (
      <div className="empty">
        <FileText size={30} />
        <b>No documents yet</b>
        <span>Upload a PDF, DOCX, XLSX or PPTX to start a workflow.</span>
      </div>
    );
  }

  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>DOCUMENT</th>
            <th>TYPE</th>
            <th>APPROVAL STATUS</th>
            <th>PROCESSING</th>
            <th>UPLOADED</th>
            {(onView || onApprove || onReject || onDownload || onDelete) && <th>ACTIONS</th>}
          </tr>
        </thead>
        <tbody>
          {docs.map((document) => {
            const approvalStatus = document.approval_status || 'pending_review';
            return (
              <tr key={document.id}>
                <td>
                  <div className="document-name">
                    <span className="file-icon"><FileIcon filename={document.filename} /></span>
                    {onView
                      ? <button className="document-link" onClick={() => onView(document)}>{document.filename}</button>
                      : <b>{document.filename}</b>}
                  </div>
                  <small>{document.property_ref || 'No property reference'}</small>
                </td>
                <td>
                  {(document.document_type || 'other').replaceAll('_', ' ')}
                  <small>{document.classification_method || 'legacy'}</small>
                </td>
                <td>
                  <span className={`badge approval-${approvalStatus}`}>
                    {approvalLabel(approvalStatus)}
                  </span>
                  {document.rejection_reason && <small>{document.rejection_reason}</small>}
                </td>
                <td>
                  <span className={`badge ${document.status}`}>
                    {(document.status || 'uploaded').replaceAll('_', ' ')}
                  </span>
                  {document.processing_error && <small>{document.processing_error}</small>}
                </td>
                <td>{document.created_at ? new Date(document.created_at).toLocaleDateString() : '—'}</td>
                {(onView || onApprove || onReject || onDownload || onDelete) && (
                  <td>
                    <div className="document-actions">
                      {onView && (
                        <button className="table-action" onClick={() => onView(document)} aria-label={`View ${document.filename}`}>
                          <Eye size={15} />View
                        </button>
                      )}
                      {approvalStatus === 'pending_review' && onApprove && (
                        <button className="table-action approve-text" onClick={() => onApprove(document)} aria-label={`Approve ${document.filename}`}>
                          <CheckCircle2 size={15} />Approve
                        </button>
                      )}
                      {approvalStatus === 'pending_review' && onReject && (
                        <button className="table-action reject-text" onClick={() => onReject(document)} aria-label={`Reject ${document.filename}`}>
                          <XCircle size={15} />Reject
                        </button>
                      )}
                      {approvalStatus === 'approved' && (
                        <span className="approval-badge approved"><CheckCircle2 size={15} />Approved</span>
                      )}
                      {approvalStatus === 'rejected' && (
                        <span className="approval-badge rejected"><XCircle size={15} />Rejected</span>
                      )}
                      {onDownload && (
                        <button className="table-action" onClick={() => onDownload(document)} aria-label={`Download ${document.filename}`}>
                          <Download size={15} />Download
                        </button>
                      )}
                      {onDelete && (
                        <button className="table-action danger-text" onClick={() => onDelete(document)} aria-label={`Delete ${document.filename}`}>
                          <Trash2 size={15} />Delete
                        </button>
                      )}
                    </div>
                  </td>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
