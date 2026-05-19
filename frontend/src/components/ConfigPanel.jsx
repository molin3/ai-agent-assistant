import { useState, useEffect } from "react";

const STORAGE_KEY = "ai_agent_config";

const apiProviders = [
  {
    value: "deepseek",
    label: "DeepSeek",
    baseUrl: "https://api.deepseek.com",
    model: "deepseek-chat",
  },
  {
    value: "tongyi",
    label: "通义千问",
    baseUrl: "https://dashscope.aliyuncs.com/compatible-mode/v1",
    model: "qwen-turbo",
  },
  {
    value: "zhipu",
    label: "智谱GLM",
    baseUrl: "https://open.bigmodel.cn/api/paas/v4",
    model: "glm-4-flash",
  },
  {
    value: "moonshot",
    label: "月之暗面",
    baseUrl: "https://api.moonshot.cn/v1",
    model: "moonshot-v1-8k",
  },
  {
    value: "custom",
    label: "自定义",
    baseUrl: "",
    model: "",
  },
];

const searchProviders = [
  { value: "tavily", label: "Tavily" },
  { value: "serper", label: "Serper.dev" },
];

function loadConfig() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) return JSON.parse(raw);
  } catch {}
  return null;
}

function saveConfig(config) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(config));
  } catch {}
}

export default function ConfigPanel({ onSuccess }) {
  const saved = loadConfig();
  const [apiProvider, setApiProvider] = useState(saved?.apiProvider || "deepseek");
  const [apiKey, setApiKey] = useState(saved?.apiKey || "");
  const [baseUrl, setBaseUrl] = useState(
    saved?.baseUrl || "https://api.deepseek.com"
  );
  const [model, setModel] = useState(saved?.model || "deepseek-chat");
  const [searchProvider, setSearchProvider] = useState(saved?.searchProvider || "tavily");
  const [searchApiKey, setSearchApiKey] = useState(saved?.searchApiKey || "");
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(false);

  // Auto-connect on mount if we have a saved config
  useEffect(() => {
    if (saved?.apiKey) {
      handleConfig(saved);
    }
  }, []);

  const handleProviderChange = (value) => {
    setApiProvider(value);
    const provider = apiProviders.find((p) => p.value === value);
    if (provider && value !== "custom") {
      setBaseUrl(provider.baseUrl);
      setModel(provider.model);
    }
  };

  const handleConfig = async (overrideConfig) => {
    const config = overrideConfig || {
      apiProvider,
      apiKey,
      baseUrl,
      model,
      searchProvider,
      searchApiKey,
    };

    if (!config.apiKey?.trim()) {
      setStatus({ type: "error", text: "请输入 API Key" });
      return;
    }
    setLoading(true);
    setStatus({ type: "loading", text: "连接中..." });
    try {
      const res = await fetch("/api/config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          api_key: config.apiKey,
          base_url: config.baseUrl,
          model: config.model,
          search_provider: config.searchProvider,
          search_api_key: config.searchApiKey,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || "配置失败");
      saveConfig({
        apiProvider: config.apiProvider,
        apiKey: config.apiKey,
        baseUrl: config.baseUrl,
        model: config.model,
        searchProvider: config.searchProvider,
        searchApiKey: config.searchApiKey,
      });
      setStatus({ type: "success", text: "连接成功！" });
      onSuccess();
    } catch (e) {
      setStatus({ type: "error", text: e.message });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="card">
      <h3>API 配置</h3>
      <div className="input-group">
        <label>API 服务商</label>
        <select
          value={apiProvider}
          onChange={(e) => handleProviderChange(e.target.value)}
          className="select-input"
        >
          {apiProviders.map((p) => (
            <option key={p.value} value={p.value}>
              {p.label}
            </option>
          ))}
        </select>
      </div>
      <div className="input-group">
        <label>API Key</label>
        <input
          type="password"
          placeholder="输入 API Key"
          value={apiKey}
          onChange={(e) => setApiKey(e.target.value)}
        />
      </div>
      <div className="input-group">
        <label>Base URL</label>
        <input
          type="text"
          value={baseUrl}
          onChange={(e) => setBaseUrl(e.target.value)}
        />
      </div>
      <div className="input-group">
        <label>Model</label>
        <input
          type="text"
          value={model}
          onChange={(e) => setModel(e.target.value)}
        />
      </div>

      <div className="config-divider"></div>

      <h3>搜索配置（可选）</h3>
      <div className="input-group">
        <label>搜索服务商</label>
        <select
          value={searchProvider}
          onChange={(e) => setSearchProvider(e.target.value)}
          className="select-input"
        >
          {searchProviders.map((p) => (
            <option key={p.value} value={p.value}>
              {p.label}
            </option>
          ))}
        </select>
      </div>
      <div className="input-group">
        <label>搜索 API Key（可选）</label>
        <input
          type="password"
          placeholder="需要搜索功能时才需要填写"
          value={searchApiKey}
          onChange={(e) => setSearchApiKey(e.target.value)}
        />
      </div>

      <button className="btn btn-primary" onClick={() => handleConfig()} disabled={loading}>
        {loading ? "连接中..." : "连接"}
      </button>
      {status && <div className={`status-msg ${status.type}`}>{status.text}</div>}
    </div>
  );
}
