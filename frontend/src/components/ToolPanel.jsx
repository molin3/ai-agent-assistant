export default function ToolPanel({ tools }) {
  const toolIcons = {
    web_search: "🔍",
    python_exec: "🐍",
    calculator: "🧮",
    file_read: "📄",
    file_write: "✏️",
  };

  if (!tools.length) return null;

  return (
    <div className="card">
      <h3>Available Tools</h3>
      <div className="tool-list">
        {tools.map((tool) => (
          <div key={tool.name} className="tool-item">
            <span className="tool-icon">{toolIcons[tool.name] || "🔧"}</span>
            <div>
              <div className="tool-name">{tool.name}</div>
              <div className="tool-desc">{tool.description}</div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
