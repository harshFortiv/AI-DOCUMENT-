import { useState } from 'react';
import {
  ChevronLeft,
  ChevronRight,
  Download,
  ExternalLink,
  Minus,
  Plus,
  Trash2,
  X,
} from 'lucide-react';
import type { DocumentRecord } from '../pages/Dashboard';

type PreviewResult = {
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

type DocumentDetails = {
  document: DocumentRecord;
};

type Props = {
  details: DocumentDetails;
  preview: PreviewResult;
  onClose: () => void;
  onDownload: () => void;
  onDelete: () => void;
};

function formatBytes(bytes?: number) {
  if (!bytes) return '—';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function PdfPreview({ preview }: { preview: PreviewResult }) {
  const [page, setPage] = useState(1);
  const [zoom, setZoom] = useState(100);
  const pageCount = preview.page_count || 1;
  const src = `${preview.url}#page=${page}&zoom=${zoom}`;

  return (
    <div className="pdf-preview">
      <div className="pdf-toolbar">
        <button
          className="icon-button"
          onClick={() => setPage((value) => Math.max(1, value - 1))}
          disabled={page <= 1}
          aria-label="Previous PDF page"
        >
          <ChevronLeft size={17} />
        </button>
        <span>{page} / {pageCount}</span>
        <button
          className="icon-button"
          onClick={() => setPage((value) => Math.min(pageCount, value + 1))}
          disabled={page >= pageCount}
          aria-label="Next PDF page"
        >
          <ChevronRight size={17} />
        </button>
        <span className="pdf-toolbar-divider" />
        <button
          className="icon-button"
          onClick={() => setZoom((value) => Math.max(50, value - 25))}
          aria-label="Zoom out"
        >
          <Minus size={17} />
        </button>
        <span>{zoom}%</span>
        <button
          className="icon-button"
          onClick={() => setZoom((value) => Math.min(300, value + 25))}
          aria-label="Zoom in"
        >
          <Plus size={17} />
        </button>
        <button
          className="outline"
          onClick={() => window.open(preview.url, '_blank', 'noopener,noreferrer')}
        >
          <ExternalLink size={15} /> Open tab
        </button>
      </div>
      <iframe
        className="pdf-frame"
        src={src}
        title="PDF document preview"
      />
    </div>
  );
}

function DocxPreview({ blocks }: { blocks: PreviewResult['blocks'] }) {
  return (
    <div className="docx-preview">
      {(blocks || []).map((block, index) => {
        if (block.type === 'table') {
          return (
            <div className="preview-table-wrap" key={index}>
              <table>
                <tbody>
                  {(block.rows || []).map((row, rowIndex) => (
                    <tr key={rowIndex}>
                      {row.map((cell, cellIndex) => (
                        <td key={cellIndex}>{cell}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          );
        }
        const Tag = block.type === 'heading'
          ? `h${Math.min(6, block.level || 1)}` as 'h1'
          : 'p';
        return (
          <Tag key={index}>
            {(block.runs || []).map((run, runIndex) => (
              <span
                key={runIndex}
                style={{ fontWeight: run.bold ? 700 : undefined, fontStyle: run.italic ? 'italic' : undefined }}
              >
                {run.text}
              </span>
            ))}
          </Tag>
        );
      })}
    </div>
  );
}

function XlsxPreview({ preview }: { preview: PreviewResult }) {
  const [sheet, setSheet] = useState(0);
  const sheets = preview.sheets || [];
  const active = sheets[sheet] || sheets[0];

  return (
    <div className="xlsx-preview">
      <div className="sheet-tabs" role="tablist">
        {sheets.map((item, index) => (
          <button
            key={item.name}
            className={index === sheet ? 'active' : ''}
            onClick={() => setSheet(index)}
            role="tab"
          >
            {item.name}
          </button>
        ))}
      </div>
      {active && (
        <div className="preview-table-wrap">
          <table>
            <tbody>
              {active.rows.map((row, rowIndex) => (
                <tr key={rowIndex}>
                  {row.map((cell, cellIndex) => (
                    <td key={cellIndex}>{cell}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function PptxPreview({ slides }: { slides: PreviewResult['slides'] }) {
  return (
    <div className="pptx-preview">
      {(slides || []).map((slide) => (
        <article key={slide.number}>
          <b>Slide {slide.number}</b>
          {slide.text.map((text, index) => <p key={index}>{text}</p>)}
        </article>
      ))}
    </div>
  );
}

export default function DocumentViewer({
  details,
  preview,
  onClose,
  onDownload,
  onDelete,
}: Props) {
  const document = details.document;
  const extension = document.filename.split('.').pop()?.toUpperCase() || 'FILE';

  return (
    <div className="document-modal-backdrop" role="presentation" onMouseDown={onClose}>
      <section
        className="document-modal"
        role="dialog"
        aria-modal="true"
        aria-label={`Preview ${document.filename}`}
        onMouseDown={(event) => event.stopPropagation()}
      >
        <header className="document-modal-head">
          <div>
            <p className="eyebrow">DOCUMENT PREVIEW</p>
            <h2>{document.filename}</h2>
          </div>
          <button className="icon-button" onClick={onClose} aria-label="Close preview">
            <X size={19} />
          </button>
        </header>

        <div className="document-modal-actions">
          <button className="outline" onClick={onDownload}>
            <Download size={15} /> Download
          </button>
          <button className="danger" onClick={onDelete}>
            <Trash2 size={15} /> Delete
          </button>
        </div>

        <div className="document-details-grid">
          <div><small>File type</small><b>{extension}</b></div>
          <div><small>File size</small><b>{formatBytes(document.size_bytes)}</b></div>
          <div><small>Upload date</small><b>{document.created_at ? new Date(document.created_at).toLocaleString() : '—'}</b></div>
          <div><small>Processing status</small><b>{document.status?.replaceAll('_', ' ') || '—'}</b></div>
          <div><small>Extraction status</small><b>{document.extraction_status?.replaceAll('_', ' ') || 'Pending'}</b></div>
          <div><small>Pages / sheets</small><b>{preview.page_count || preview.sheet_count || preview.slide_count || '—'}</b></div>
        </div>
        {document.processing_error && (
          <p className="document-processing-error">{document.processing_error}</p>
        )}

        <div className="document-render-area">
          {preview.kind === 'pdf' && preview.url && <PdfPreview preview={preview} />}
          {preview.kind === 'docx' && <DocxPreview blocks={preview.blocks} />}
          {preview.kind === 'xlsx' && <XlsxPreview preview={preview} />}
          {preview.kind === 'pptx' && <PptxPreview slides={preview.slides} />}
          {preview.kind === 'txt' && <pre className="text-preview">{preview.text}</pre>}
          {preview.kind === 'unsupported' && (
            <div className="preview-unavailable">
              <b>Preview unavailable</b>
              <span>{preview.message}</span>
              <button className="outline" onClick={onDownload}>
                <Download size={15} /> Download original
              </button>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
