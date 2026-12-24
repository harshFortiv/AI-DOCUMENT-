import { useEffect, useState } from 'react';
import { ShieldCheck } from 'lucide-react';
import { api } from '../lib/api';

type AuditLog = {
  id: string;
  actor_id?: string;
  action: string;
  entity_type: string;
  entity_id?: string;
  created_at: string;
};

export default function Audit() {
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [error, setError] = useState('');

  useEffect(() => {
    api('/audit')
      .then(setLogs)
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : 'Unable to load audit logs.'));
  }, []);

  return (
    <>
      <div className="page-intro">
        <div>
          <p className="eyebrow">COMPLIANCE RECORD</p>
          <h1>Audit log</h1>
          <p>Review recorded actions across the PropertyDoc AI workspace.</p>
        </div>
        <span className="count-pill">{logs.length} records</span>
      </div>
      {error && <p className="error">{error}</p>}
      <section className="panel">
        <div className="panel-head">
          <div>
            <p className="eyebrow">RECENT ACTIVITY</p>
            <h3>Workspace audit trail</h3>
          </div>
          <ShieldCheck size={20} />
        </div>
        {!logs.length ? (
          <div className="empty">
            <ShieldCheck size={30} />
            <b>No audit activity yet</b>
            <span>Recorded actions will appear here.</span>
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>TIME</th><th>ACTION</th><th>ENTITY</th><th>ACTOR</th></tr>
              </thead>
              <tbody>
                {logs.map((log) => (
                  <tr key={log.id}>
                    <td>{log.created_at ? new Date(log.created_at).toLocaleString() : '—'}</td>
                    <td><b>{log.action}</b></td>
                    <td>{log.entity_type}{log.entity_id ? ` · ${log.entity_id}` : ''}</td>
                    <td>{log.actor_id || 'System'}</td>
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
