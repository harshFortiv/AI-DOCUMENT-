type Field = {
  field_name?: string;
  field_key?: string;
  value?: unknown;
  field_value?: unknown;
  confidence?: number;
  source_page?: number | null;
  verification_status?: string;
};

type Props = {
  fields: Field[] | Record<string, Field>;
};

function displayValue(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—';
  if (Array.isArray(value)) return value.join(', ');
  if (typeof value === 'object') return JSON.stringify(value);
  return String(value);
}

export default function DocumentPreview({ fields }: Props) {
  const entries = Array.isArray(fields)
    ? fields
    : Object.entries(fields).map(([key, field]) => ({
        ...field,
        field_name: field.field_name || key,
        value: field.value,
      }));

  if (!entries.length) {
    return (
      <div className="empty preview-empty">
        <b>No extracted fields</b>
        <span>No factual fields were detected in this document.</span>
      </div>
    );
  }

  return (
    <div className="field-preview">
      {entries.map((field, index) => {
        const name = field.field_name || field.field_key || `Field ${index + 1}`;
        const value = field.value ?? field.field_value;
        const confidence = Math.max(0, Math.min(1, field.confidence || 0));
        const status = field.verification_status || 'unverified';

        return (
          <article className="field-card" key={`${name}-${index}`}>
            <div className="field-card-head">
              <b>{name.replaceAll('_', ' ')}</b>
              <span className={`confidence ${confidence >= 0.75 ? 'high' : 'low'}`}>
                {Math.round(confidence * 100)}%
              </span>
            </div>
            <p>{displayValue(value)}</p>
            <small>
              Source page {field.source_page || '—'} · {status.replaceAll('_', ' ')}
            </small>
          </article>
        );
      })}
    </div>
  );
}
