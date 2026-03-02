import { useMemo, useState } from 'react';
import { parseBulk, parseSingle } from './api';

function prettyJson(value) {
  return JSON.stringify(value, null, 2);
}

function fallbackRulesFromResult(resultPayload) {
  const payload = resultPayload?.result || {};
  const rules = [];
  const services = payload?.services_offered;
  const percentPattern = /(\d+(?:\.\d+)?)\s*%/g;

  if (!services || typeof services !== 'object') {
    return rules;
  }

  const addRule = (category, sourceText) => {
    if (typeof sourceText !== 'string') return;
    const matches = [...sourceText.matchAll(percentPattern)];
    if (!matches.length) return;
    const onMatch = sourceText.match(/\bon\s+([A-Za-z][A-Za-z0-9&/,\- ]{1,80})/i);
    const serviceName = (onMatch?.[1] || category || 'general_service').split(',')[0].trim();
    matches.forEach((m) => {
      rules.push({
        service_name: serviceName,
        service_ids: [],
        mapped_service_names: [],
        discount_percent: Number(m[1]),
        category,
        source_text: sourceText,
      });
    });
  };

  Object.entries(services).forEach(([category, value]) => {
    if (typeof value === 'string') {
      addRule(category, value);
    } else if (Array.isArray(value)) {
      value.forEach((item) => {
        if (typeof item === 'string') addRule(category, item);
      });
    }
  });

  return rules;
}

function normalizeRulesFromSingle(result) {
  let rules = result?.result?.rules || [];
  if (!rules.length) {
    rules = fallbackRulesFromResult(result);
  }
  return rules.map((rule) => ({
    'Service Name in Document': rule.service_name || '',
    'Mapped Service IDs (Master Table)': (rule.service_ids || []).join(', ') || 'N/A',
    'Mapped Service Names (Master Table)': (rule.mapped_service_names || []).join(', ') || 'N/A',
    'Discount % in Document': rule.discount_percent ?? '',
    Category: rule.category || '',
    'Source Text': rule.source_text || '',
  }));
}

function normalizeRulesForBulk(bulkPayload) {
  const directRows = bulkPayload?.bulk_rules_table || [];
  if (directRows.length) {
    return directRows.map((row) => ({
      file_name: row.file_name || '',
      company_name: row.company_name || '',
      service_name_in_document: row.service_name_in_document || '',
      mapped_service_ids_from_table: row.mapped_service_ids_from_table || [],
      mapped_service_names_from_table: row.mapped_service_names_from_table || [],
      discount_percent_in_document: row.discount_percent_in_document ?? '',
      summary: row.summary || '',
    }));
  }

  const derived = [];
  const results = bulkPayload?.results || [];
  results.forEach((item) => {
    if (item?.status !== 'success') return;
    const fileName = item.file_name || '';
    const companyName = item?.result?.company_details?.name || 'N/A';
    const rules = item?.result?.rules || fallbackRulesFromResult(item);
    rules.forEach((rule) => {
      const ids = rule.service_ids || [];
      const names = rule.mapped_service_names || [];
      derived.push({
        file_name: fileName,
        company_name: companyName,
        service_name_in_document: rule.service_name || '',
        mapped_service_ids_from_table: ids,
        mapped_service_names_from_table: names,
        discount_percent_in_document: rule.discount_percent ?? '',
        summary: `${rule.discount_percent ?? 'N/A'}% discount on ${rule.service_name || 'service'} (${ids.join(', ') || 'N/A'}) for ${companyName}`,
      });
    });
  });
  return derived;
}

export default function App() {
  const [mode, setMode] = useState('single');
  const [singleFile, setSingleFile] = useState(null);
  const [bulkFiles, setBulkFiles] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [singleResult, setSingleResult] = useState(null);
  const [bulkResult, setBulkResult] = useState(null);

  const singleRules = useMemo(() => normalizeRulesFromSingle(singleResult), [singleResult]);
  const bulkRules = useMemo(() => normalizeRulesForBulk(bulkResult), [bulkResult]);

  async function onRunSingle() {
    if (!singleFile) {
      setError('Please select a file for single upload.');
      return;
    }
    setError('');
    setLoading(true);
    try {
      const result = await parseSingle({ file: singleFile });
      if (result?.status !== 'success') {
        setError(result?.error || 'Single upload failed');
        setSingleResult(null);
        return;
      }
      setSingleResult(result);
      setBulkResult(null);
    } catch (e) {
      setError(e.message || 'Single upload failed');
    } finally {
      setLoading(false);
    }
  }

  async function onRunBulk() {
    if (!bulkFiles.length) {
      setError('Please select one or more files for bulk upload.');
      return;
    }
    setError('');
    setLoading(true);
    try {
      const result = await parseBulk({ files: bulkFiles });
      if (result?.status !== 'success') {
        setError(result?.error || 'Bulk upload failed');
        setBulkResult(null);
        return;
      }
      setBulkResult(result);
      setSingleResult(null);
    } catch (e) {
      setError(e.message || 'Bulk upload failed');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="app-root">
      <header className="top-header">
        <div className="brand-wrap">
          <img
            src="/max_logo.jpeg"
            alt="MAX Healthcare logo"
            className="logo"
            onError={(e) => {
              e.currentTarget.src = '/logo-placeholder.svg';
            }}
          />
          <div>
            <h1>Universal IOM Document Converter</h1>
            <p>Single and bulk extraction with service mapping and rule generation</p>
          </div>
        </div>
      </header>

      <main className="content-shell">
        <section className="panel controls-panel">
          <div className="control-head">
            <h2>Extraction Workspace</h2>
            <p>Supports RTF, TXT, JSON, Excel, CSV, PDF, and images.</p>
          </div>

          <div className="mode-switch">
            <button className={mode === 'single' ? 'active' : ''} onClick={() => setMode('single')}>
              Single Upload
            </button>
            <button className={mode === 'bulk' ? 'active' : ''} onClick={() => setMode('bulk')}>
              Bulk Upload
            </button>
          </div>

          {mode === 'single' ? (
            <div className="upload-block">
              <input
                type="file"
                onChange={(e) => setSingleFile(e.target.files?.[0] || null)}
                accept=".rtf,.txt,.json,.xlsx,.xls,.csv,.pdf,.png,.jpg,.jpeg,.bmp,.tif,.tiff"
              />
              <button onClick={onRunSingle} disabled={loading}>
                {loading ? 'Processing...' : 'Run Single Extraction'}
              </button>
            </div>
          ) : (
            <div className="upload-block">
              <input
                type="file"
                multiple
                onChange={(e) => setBulkFiles(Array.from(e.target.files || []))}
                accept=".rtf,.txt,.json,.xlsx,.xls,.csv,.pdf,.png,.jpg,.jpeg,.bmp,.tif,.tiff"
              />
              <button onClick={onRunBulk} disabled={loading}>
                {loading ? 'Processing...' : 'Run Bulk Extraction'}
              </button>
            </div>
          )}

          {error && <p className="error">{error}</p>}
        </section>

        {singleResult && (
          <>
            <section className="panel metrics-grid">
              <div><span>Status</span><strong>{singleResult.status}</strong></div>
              <div><span>File Type</span><strong>{singleResult.file_type || 'N/A'}</strong></div>
              <div><span>LLM Used</span><strong>{singleResult.used_llm ? 'Yes' : 'No'}</strong></div>
              <div><span>Completeness</span><strong>{singleResult.stats?.extraction_rate || 'N/A'}</strong></div>
            </section>

            <section className="panel">
              <h3>Rules Table</h3>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      {singleRules[0] ? Object.keys(singleRules[0]).map((k) => <th key={k}>{k}</th>) : null}
                    </tr>
                  </thead>
                  <tbody>
                    {singleRules.map((row, idx) => (
                      <tr key={idx}>
                        {Object.values(row).map((v, cidx) => <td key={cidx}>{String(v)}</td>)}
                      </tr>
                    ))}
                  </tbody>
                </table>
                {!singleRules.length && <p className="empty">No rules detected.</p>}
              </div>
            </section>

            <section className="panel">
              <h3>Parsed JSON</h3>
              <pre>{prettyJson(singleResult.result || {})}</pre>
            </section>
          </>
        )}

        {bulkResult && (
          <>
            <section className="panel metrics-grid">
              <div><span>Total Files</span><strong>{bulkResult.total_files}</strong></div>
              <div><span>Success</span><strong>{bulkResult.success_count}</strong></div>
              <div><span>Failed</span><strong>{bulkResult.failed_count}</strong></div>
              <div><span>Rules Rows</span><strong>{bulkRules.length}</strong></div>
            </section>

            <section className="panel">
              <h3>Bulk Rules Table</h3>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>File Name</th>
                      <th>Company Name</th>
                      <th>Service Name in Document</th>
                      <th>Mapped Service IDs (Master Table)</th>
                      <th>Mapped Service Names (Master Table)</th>
                      <th>Discount % in Document</th>
                      <th>Summary</th>
                    </tr>
                  </thead>
                  <tbody>
                    {bulkRules.map((row, idx) => (
                      <tr key={idx}>
                        <td>{row.file_name}</td>
                        <td>{row.company_name}</td>
                        <td>{row.service_name_in_document}</td>
                        <td>{(row.mapped_service_ids_from_table || []).join(', ') || 'N/A'}</td>
                        <td>{(row.mapped_service_names_from_table || []).join(', ') || 'N/A'}</td>
                        <td>{row.discount_percent_in_document}</td>
                        <td>{row.summary}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {!bulkRules.length && <p className="empty">No bulk rules detected.</p>}
              </div>
            </section>

            <section className="panel">
              <h3>Bulk File Status</h3>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>File Name</th>
                      <th>Status</th>
                      <th>File Type</th>
                      <th>Error</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(bulkResult.results || []).map((row, idx) => (
                      <tr key={idx}>
                        <td>{row.file_name}</td>
                        <td>{row.status}</td>
                        <td>{row.file_type || 'N/A'}</td>
                        <td>{row.error || '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            <section className="panel">
              <h3>Bulk Response (raw)</h3>
              <pre>{prettyJson(bulkResult)}</pre>
            </section>
          </>
        )}
      </main>
    </div>
  );
}
