import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';

class EditorErrorBoundary extends React.Component<
  { children: React.ReactNode },
  { error: Error | null }
> {
  constructor(props: { children: React.ReactNode }) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error: Error) {
    return { error };
  }

  render() {
    if (this.state.error) {
      return (
        <div
          style={{
            minHeight: '100vh',
            background: '#0f172a',
            color: '#f8fafc',
            padding: 32,
            fontFamily: 'system-ui, sans-serif',
          }}
        >
          <h2 style={{ color: '#f87171', marginTop: 0 }}>Level Editor encountered a render error</h2>
          <pre
            style={{
              background: '#020617',
              border: '1px solid #334155',
              borderRadius: 6,
              padding: 14,
              color: '#fca5a5',
              overflowX: 'auto',
              fontSize: 12,
            }}
          >
            {this.state.error.message}
            {'\n'}
            {this.state.error.stack}
          </pre>
          <button
            onClick={() => window.location.reload()}
            style={{
              marginTop: 12,
              padding: '8px 14px',
              background: '#0284c7',
              color: '#fff',
              border: 'none',
              borderRadius: 6,
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            Reload Level Editor
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <EditorErrorBoundary>
      <App />
    </EditorErrorBoundary>
  </React.StrictMode>
);
