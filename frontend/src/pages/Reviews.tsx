import { useEffect, useState } from 'react';
import { ClipboardCheck, Check, X, RotateCcw } from 'lucide-react';
import { api } from '../lib/api';

export default function Reviews() {
  const [tasks, setTasks] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [comment, setComment] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState('');

  async function load() {
    try {
      setTasks(await api('/reviews'));
      setError('');
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : 'Unable to load reviews.');
    }
  }

  useEffect(() => {
    void load();
  }, []);

  async function open(task: any) {
    try {
      setSelected(await api(`/reviews/${task.id}`));
      setError('');
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : 'Unable to load review details.');
    }
  }

  async function decide(id: string, decision: string) {
    setBusy(id);
    try {
      await api(`/reviews/${id}/decision`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ decision, note: notes[id] || null }),
      });
      await load();
      setSelected(null);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : 'Unable to record decision.');
    } finally {
      setBusy('');
    }
  }

  async function addComment() {
    if (!selected || !comment.trim()) return;
    try {
      await api(`/reviews/${selected.task.id}/comments`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ comment }),
      });
      setComment('');
      setSelected(await api(`/reviews/${selected.task.id}`));
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : 'Unable to add comment.');
    }
  }

  return (
    <>
      <div className="page-intro">
        <div>
          <p className="eyebrow">HUMAN-IN-THE-LOOP</p>
          <h1>Review dashboard</h1>
          <p>Review validation findings, deviations and approval history.</p>
        </div>
        <span className="count-pill">{tasks.length} pending</span>
      </div>
      {error && <p className="error">{error}</p>}
      {!tasks.length ? (
        <div className="empty panel"><ClipboardCheck size={34} /><b>You're all caught up</b></div>
      ) : tasks.map((task) => (
        <article className="review-card" key={task.id}>
          <div className="review-top">
            <div>
              <span className="badge needs_review">{task.status.replaceAll('_', ' ')}</span>
              <h3>{task.documents?.filename || 'Document'}</h3>
              <p>{task.reason || 'Validation requires human review.'}</p>
            </div>
            <button className="outline" onClick={() => open(task)}>Open review</button>
          </div>
        </article>
      ))}

      {selected && (
        <section className="panel">
          <div className="panel-head">
            <div>
              <p className="eyebrow">REVIEW DETAILS</p>
              <h3>{selected.document?.filename || 'Document'}</h3>
            </div>
          </div>
          <p>{selected.findings?.length || 0} validation findings · {selected.deviations?.length || 0} deviations</p>
          <label>
            Reviewer comment
            <textarea value={comment} onChange={(event) => setComment(event.target.value)} />
          </label>
          <button className="outline" onClick={addComment}>Add comment</button>
          <label>
            Decision note
            <textarea value={notes[selected.task.id] || ''} onChange={(event) => setNotes({ ...notes, [selected.task.id]: event.target.value })} />
          </label>
          <div className="review-actions">
            <button disabled={busy === selected.task.id} className="outline" onClick={() => decide(selected.task.id, 'changes_requested')}><RotateCcw size={15} /> Request changes</button>
            <button disabled={busy === selected.task.id} className="danger" onClick={() => decide(selected.task.id, 'rejected')}><X size={15} /> Reject</button>
            <button disabled={busy === selected.task.id} className="primary" onClick={() => decide(selected.task.id, 'approved')}><Check size={15} /> Approve</button>
          </div>
        </section>
      )}
    </>
  );
}
