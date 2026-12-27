import { useEffect, useState, type FormEvent } from 'react';
import { NavLink, Route, Routes } from 'react-router-dom';
import {
  ClipboardCheck,
  FileCog,
  FileText,
  FileSearch,
  LayoutDashboard,
  LogOut,
  ShieldCheck,
  Workflow,
} from 'lucide-react';
import type { Session } from '@supabase/supabase-js';
import {
  getValidSession,
  supabase,
  supabaseConfigError,
} from './lib/supabase';
import Dashboard from './pages/Dashboard';
import Documents from './pages/Documents';
import Reviews from './pages/Reviews';
import Audit from './pages/Audit';
import Templates from './pages/Templates';
import ValidationDashboard from './pages/ValidationDashboard';
import DeviationAnalysis from './pages/DeviationAnalysis';

export default function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [authReady, setAuthReady] = useState(false);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [role, setRole] = useState('viewer');

  useEffect(() => {
    if (!supabase) {
      setError(supabaseConfigError || 'Supabase is unavailable.');
      setAuthReady(true);
      return;
    }

    let active = true;
    let subscription: { unsubscribe: () => void } | undefined;

    void getValidSession()
      .then((session) => {
        if (!active) return;
        setSession(session);
      })
      .catch((reason: unknown) => {
        if (active) {
          setError(
            reason instanceof Error
              ? reason.message
              : 'Unable to connect to Supabase authentication.',
          );
          setSession(null);
        }
      })
      .finally(() => {
        if (active) setAuthReady(true);
      });

    try {
      const result = supabase.auth.onAuthStateChange((_event, nextSession) => {
        if (active) setSession(nextSession);
      });
      subscription = result.data.subscription;
    } catch {
      setError('Unable to subscribe to Supabase authentication.');
    }

    return () => {
      active = false;
      subscription?.unsubscribe();
    };
  }, []);

  useEffect(() => {
    if (!session || !supabase) return;

    void (async () => {
      try {
        const { data } = await supabase
          .from('profiles')
          .select('role')
          .eq('id', session.user.id)
          .maybeSingle();
        setRole(data?.role || 'viewer');
      } catch {
        setRole('viewer');
      }
    })();
  }, [session]);

  async function login(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError('');

    if (!supabase) {
      setError(supabaseConfigError || 'Supabase is unavailable.');
      setBusy(false);
      return;
    }

    try {
      const { error: signInError } = await supabase.auth.signInWithPassword({
        email,
        password,
      });
      if (signInError) setError(signInError.message);
    } catch {
      setError('Unable to connect to Supabase authentication.');
    } finally {
      setBusy(false);
    }
  }

  async function logout() {
    if (!supabase) return;
    try {
      await supabase.auth.signOut();
    } catch {
      setError('Unable to sign out. Please reload the page.');
    }
  }

  if (!session) {
    return (
      <main className="auth-shell">
        <section className="auth-card">
          <div className="brand-mark">PD</div>
          <p className="eyebrow">FORTIV SOLUTIONS · REAL ESTATE</p>
          <h1>PropertyDoc <span>AI</span></h1>
          <p className="muted">Document intelligence and approval workspace</p>
          <form onSubmit={login}>
            <label>
              Email address
              <input
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                required
                placeholder="you@company.com"
              />
            </label>
            <label>
              Password
              <input
                type="password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                required
                placeholder="Your password"
              />
            </label>
            {error && <p className="error">{error}</p>}
            <button className="primary full" disabled={busy || !authReady}>
              {busy ? 'Signing in…' : authReady ? 'Sign in securely' : 'Checking session…'}
            </button>
          </form>
          <p className="tiny">Accounts are provisioned through your organisation's Supabase Auth project.</p>
        </section>
      </main>
    );
  }

  const canReview = ['admin', 'legal', 'documentation'].includes(role);
  const canManageTemplates = ['admin', 'legal'].includes(role);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">PD</div>
          <div><b>PropertyDoc AI</b><small>WORKSPACE</small></div>
        </div>
        <div className="workspace-label">OPERATIONS</div>
        <nav>
          <NavLink to="/"><LayoutDashboard size={18} />Overview</NavLink>
          <NavLink to="/documents"><FileText size={18} />Documents</NavLink>
          {canReview && <NavLink to="/reviews"><ClipboardCheck size={18} />Review queue</NavLink>}
          <NavLink to="/validation"><FileSearch size={18} />Validation</NavLink>
          <NavLink to="/deviations"><Workflow size={18} />Deviations</NavLink>
          {canManageTemplates && <NavLink to="/templates"><FileCog size={18} />Templates</NavLink>}
          {canReview && <NavLink to="/audit"><ShieldCheck size={18} />Audit log</NavLink>}
        </nav>
        <div className="side-bottom">
          <div className="user-chip">
            <div className="avatar">{session.user.email?.[0]?.toUpperCase()}</div>
            <div><b>{session.user.email}</b><small>{role}</small></div>
          </div>
          <button className="logout" onClick={logout}><LogOut size={16} /> Sign out</button>
        </div>
      </aside>
      <main className="main">
        <header className="topbar">
          <div>
            <span className="eyebrow">PROPERTY OPERATIONS</span>
            <h2>Document intelligence</h2>
          </div>
          <div className="secure"><ShieldCheck size={16} /> Secure workspace</div>
        </header>
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route
            path="/documents"
            element={<Documents canApprove={['admin', 'legal'].includes(role)} />}
          />
          <Route path="/reviews" element={<Reviews />} />
          <Route path="/validation" element={<ValidationDashboard />} />
          <Route path="/deviations" element={<DeviationAnalysis />} />
          <Route path="/templates" element={<Templates />} />
          <Route path="/audit" element={<Audit />} />
          <Route path="*" element={<Dashboard />} />
        </Routes>
        <footer>PropertyDoc AI <span>· Human approval remains mandatory for exceptions</span></footer>
      </main>
    </div>
  );
}
