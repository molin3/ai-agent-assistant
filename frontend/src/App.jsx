import { Component, useState, useEffect } from "react";
import ConfigPanel from "./components/ConfigPanel";
import ToolPanel from "./components/ToolPanel";
import ChatWindow from "./components/ChatWindow";
import "./App.css";

class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div style={{ padding: 40, textAlign: "center" }}>
          <h2>Something went wrong</h2>
          <p style={{ color: "#666", margin: "12px 0" }}>
            {this.state.error?.message || "Unknown error"}
          </p>
          <button
            onClick={() => {
              this.setState({ hasError: false });
              window.location.reload();
            }}
            style={{
              padding: "8px 16px",
              background: "#4a90d9",
              color: "#fff",
              border: "none",
              borderRadius: 6,
              cursor: "pointer",
            }}
          >
            Reload
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

function App() {
  const [configured, setConfigured] = useState(false);
  const [tools, setTools] = useState([]);

  useEffect(() => {
    fetch("/api/tools")
      .then((res) => res.json())
      .then((data) => setTools(data.tools || []))
      .catch(() => {});
  }, []);

  return (
    <ErrorBoundary>
      <div className="app">
        <header className="app-header">
          <h1>AI Agent</h1>
          <p className="subtitle">Smart assistant with tool use capabilities</p>
        </header>

        <div className="app-body">
          <aside className="sidebar">
            <ConfigPanel onSuccess={() => setConfigured(true)} />
            <ToolPanel tools={tools} />
          </aside>

          <main className="main-content">
            <ChatWindow disabled={!configured} />
          </main>
        </div>
      </div>
    </ErrorBoundary>
  );
}

export default App;
