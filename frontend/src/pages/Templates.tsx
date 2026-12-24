import { useEffect, useState, type FormEvent } from 'react';
import { FileCog, Plus, RefreshCw } from 'lucide-react';
import { api } from '../lib/api';

type Template = {
  id: string;
  category: string;
  name: string;
  version: number;
  rules: Record<string, unknown>;
  is_active: boolean;
  lifecycle_status: string;
  source_filename?: string;
  rejection_reason?: string;
};

const DEFAULT_RULES = JSON.stringify({
  mandatory_fields: [],
  field_rules: {},
  clauses: [],
}, null, 2);

export default function Templates() {
  const [templates, setTemplates] = useState<Template[]>([]);
  const [category, setCategory] = useState('sale_agreement');
  const [name, setName] = useState('');
  const [rules, setRules] = useState(DEFAULT_RULES);
  const [activate, setActivate] = useState(true);
  const [baselineFile, setBaselineFile] = useState<File | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      setTemplates(await api('/templates'));
      setError('');
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : 'Unable to load templates.');
    }
  }

  useEffect(() => {
    void load();
  }, []);

  async function save(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      if (baselineFile) {
        const form = new FormData();
        form.append('name', name);
        form.append('category', category);
        form.append('file', baselineFile);
        await api('/templates/register', { method: 'POST', body: form });
        setName('');
        setBaselineFile(null);
        await load();
        return;
      }

      const parsedRules = JSON.parse(rules);
      await api(editingId ? `/templates/${editingId}` : '/templates', {
        method: editingId ? 'PUT' : 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          category,
          name,
          rules: parsedRules,
          activate,
        }),
      });
      setName('');
      setRules(DEFAULT_RULES);
      setEditingId(null);
      await load();
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : 'Unable to save template.');
    } finally {
      setBusy(false);
    }

  }

  function edit(template: Template) {
    setEditingId(template.id);
    setCategory(template.category);
    setName(template.name);
    setRules(JSON.stringify(template.rules, null, 2));
    setActivate(true);
  }

  async function setActive(template: Template, active: boolean) {
    setError('');
    try {
      await api(`/templates/${template.id}/${active ? 'activate' : 'deactivate'}`, {
        method: 'PUT',
      });
      await load();
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : 'Unable to update template.');
    }

  }

  async function lifecycle(template: Template, action: string) {
    setError('');
    try {
      let reason = '';
      if (action === 'reject') {
        reason = window.prompt('Rejection reason') || '';
        if (!reason.trim()) return;
      }
      await api(`/templates/${template.id}/${action}`, {
        method: 'POST',
        headers: action === 'reject'
          ? { 'Content-Type': 'application/json' }
          : undefined,
        body: action === 'reject'
          ? JSON.stringify({ reason })
          : undefined,
      });
      await load();
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : 'Unable to update template lifecycle.');
    }
  }

  return (
    <>
      <div className="page-intro">
        <div>
          <p className="eyebrow">ADMINISTRATION</p>
          <h1>Template management</h1>
          <p>Create versioned validation templates for each document category.</p>
        </div>
        <button className="icon-button" onClick={load}><RefreshCw size={16} /></button>
      </div>

      {error && <p className="error">{error}</p>}

      <section className="upload-panel">
        <div className="upload-copy">
          <div className="upload-icon"><FileCog size={25} /></div>
          <h3>Create template version</h3>
          <p>Rules are stored as JSON and become active only when selected.</p>
        </div>
        <form className="upload-form" onSubmit={save}>
          <label>
            Category
            <select value={category} onChange={(event) => setCategory(event.target.value)}>
              <option value="sale_agreement">Sale agreement</option>
              <option value="allotment_letter">Allotment letter</option>
              <option value="lease_agreement">Lease agreement</option>
              <option value="rental_agreement">Rental agreement</option>
              <option value="kyc">KYC document</option>
            </select>
          </label>
          <label>
            Template name
            <input value={name} onChange={(event) => setName(event.target.value)} required />
          </label>
          <label className="file-input">
            Upload original baseline document
            <input
              type="file"
              accept=".pdf,.docx,.txt,.csv"
              onChange={(event) => setBaselineFile(event.target.files?.[0] || null)}
            />
          </label>
          <label className="template-rules">
            Validation rules JSON
            <textarea value={rules} onChange={(event) => setRules(event.target.value)} />
          </label>
          <label>
            Activate after creation
            <input type="checkbox" checked={activate} onChange={(event) => setActivate(event.target.checked)} />
          </label>
          <button className="primary" disabled={busy || !name}>
          <Plus size={16} /> {busy ? 'Saving…' : baselineFile ? 'Register baseline' : editingId ? 'Save new version' : 'Create version'}
          </button>
        </form>
      </section>

      <section className="panel">
        <div className="panel-head">
          <div>
            <p className="eyebrow">VERSION HISTORY</p>
            <h3>Validation templates</h3>
          </div>
        </div>
        {!templates.length ? (
          <div className="empty"><FileCog size={30} /><b>No templates</b></div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>CATEGORY</th><th>NAME</th><th>VERSION</th><th>STATUS</th><th>SOURCE</th><th>ACTION</th></tr></thead>
              <tbody>
                {templates.map((template) => (
                  <tr key={template.id}>
                    <td>{template.category.replaceAll('_', ' ')}</td>
                    <td><b>{template.name}</b></td>
                    <td>v{template.version}</td>
                    <td><span className={`badge ${template.lifecycle_status === 'APPROVED' ? 'approved' : 'needs_review'}`}>{template.lifecycle_status.replaceAll('_', ' ')}</span></td>
                    <td>{template.source_filename || 'JSON rules'}</td>
                    <td>
                      <button className="outline" onClick={() => edit(template)}>Edit</button>
                      {template.lifecycle_status === 'DRAFT' && (
                        <button className="outline" onClick={() => lifecycle(template, 'submit')}>Submit</button>
                      )}
                      {template.lifecycle_status === 'PENDING_APPROVAL' && (
                        <>
                          <button className="outline" onClick={() => lifecycle(template, 'approve')}>Approve</button>
                          <button className="danger" onClick={() => lifecycle(template, 'reject')}>Reject</button>
                        </>
                      )}
                      <button
                        className="outline"
                        disabled={!template.is_active && template.lifecycle_status !== 'APPROVED'}
                        onClick={() => setActive(template, !template.is_active)}
                      >
                        {template.is_active ? 'Deactivate' : template.lifecycle_status === 'APPROVED' ? 'Activate' : 'Activate unavailable'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
