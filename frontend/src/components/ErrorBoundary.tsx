import { Component, type ErrorInfo, type ReactNode } from 'react';

type Props = { children: ReactNode };
type State = { hasError: boolean };

export default class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false };

  static getDerivedStateFromError(): State {
    return { hasError: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('PropertyDoc AI render error', error, info.componentStack);
  }

  render() {
    if (this.state.hasError) {
      return (
        <main className="auth-shell">
          <section className="auth-card">
            <div className="brand-mark">PD</div>
            <h1>PropertyDoc <span>AI</span></h1>
            <p className="muted">The application encountered an unexpected error.</p>
            <p className="error">Reload the page. If the problem continues, check the frontend console and configuration.</p>
            <button className="primary full" onClick={() => window.location.reload()}>
              Reload application
            </button>
          </section>
        </main>
      );
    }

    return this.props.children;
  }
}
