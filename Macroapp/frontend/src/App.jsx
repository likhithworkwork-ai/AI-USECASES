import { useRef, useState } from "react";

const ACCEPTED_TYPES = ".xlsx,.xlsm,.xls,.csv";
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000").replace(/\/$/, "");
const API_URL = `${API_BASE_URL}/analyze-upload`;

export default function App() {
  const inputRef = useRef(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [statusMessage, setStatusMessage] = useState("");
  const [errorMessage, setErrorMessage] = useState("");
  const [analysisPlan, setAnalysisPlan] = useState(null);
  const [generatedApplication, setGeneratedApplication] = useState(null);
  const [downloadPackage, setDownloadPackage] = useState(null);
  const [vbaStatus, setVbaStatus] = useState("");
  const [vbaMessage, setVbaMessage] = useState("");

  function updateSelectedFile(file) {
    setSelectedFile(file ?? null);
    setStatusMessage("");
    setErrorMessage("");
    setAnalysisPlan(null);
    setGeneratedApplication(null);
    setDownloadPackage(null);
    setVbaStatus("");
    setVbaMessage("");
  }

  function handleBrowseChange(event) {
    updateSelectedFile(event.target.files?.[0] ?? null);
  }

  function handleDragOver(event) {
    event.preventDefault();
    setIsDragging(true);
  }

  function handleDragLeave(event) {
    event.preventDefault();
    setIsDragging(false);
  }

  function handleDrop(event) {
    event.preventDefault();
    setIsDragging(false);
    updateSelectedFile(event.dataTransfer.files?.[0] ?? null);
  }

  async function handleUpload() {
    if (!selectedFile) return;

    const formData = new FormData();
    formData.append("file", selectedFile);

    try {
      setIsUploading(true);
      setErrorMessage("");
      setStatusMessage("Processing workbook...");
      setAnalysisPlan(null);
      setGeneratedApplication(null);
      setDownloadPackage(null);

      const response = await fetch(API_URL, {
        method: "POST",
        body: formData
      });

      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "Upload failed.");
      }

      setStatusMessage(data.message || "File processed successfully.");
      setVbaStatus(data.vba_status || "");
      setVbaMessage(data.vba_message || "");
      setAnalysisPlan(data.structured_output || null);
      setGeneratedApplication(data.generated_application || null);
      setDownloadPackage(data.download_package || null);
    } catch (error) {
      setStatusMessage("");
      setErrorMessage(error.message || "Upload failed.");
    } finally {
      setIsUploading(false);
    }
  }

  return (
    <div className="shell">
      <div className="orb orbOne" />
      <div className="orb orbTwo" />

      <main className="page">
        <section className="hero">
          <p className="eyebrow">Excel Intake</p>
          <h1>Upload a workbook for processing</h1>
          <p className="subtitle">
            This frontend is focused only on file upload for now. Once the upload flow is in place,
            we can decide how to show the processed output.
          </p>
        </section>

        <section className="panel">
          <div className="panelHeader">
            <div>
              <p className="sectionTag">Phase 1 UI</p>
              <h2>Excel File Upload</h2>
            </div>
            <button className="secondaryButton" type="button" onClick={() => inputRef.current?.click()}>
              Browse Files
            </button>
          </div>

          <label
            className={`dropzone ${isDragging ? "dragging" : ""}`}
            htmlFor="excel-input"
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
          >
            <input
              ref={inputRef}
              id="excel-input"
              className="hiddenInput"
              type="file"
              accept={ACCEPTED_TYPES}
              onChange={handleBrowseChange}
            />

            <div className="fileBadge">XLS</div>
            <h3>{selectedFile ? "Workbook selected" : "Drop an Excel file here"}</h3>
            <p>
              {selectedFile
                ? selectedFile.name
                : "Drag and drop or click to choose .xlsx, .xlsm, .xls, or .csv"}
            </p>
          </label>

          <div className="metaGrid">
            <div className="metaCard">
              <span className="metaLabel">File Name</span>
              <strong>{selectedFile?.name ?? "No file selected"}</strong>
            </div>
            <div className="metaCard">
              <span className="metaLabel">File Size</span>
              <strong>{selectedFile ? formatBytes(selectedFile.size) : "-"}</strong>
            </div>
            <div className="metaCard">
              <span className="metaLabel">Current State</span>
              <strong>{selectedFile ? "Ready to send" : "Waiting for upload"}</strong>
            </div>
          </div>

          <div className="actions">
            <button className="primaryButton" type="button" disabled={!selectedFile || isUploading} onClick={handleUpload}>
              {isUploading ? "Processing..." : "Upload Workbook"}
            </button>
          </div>

          {statusMessage ? <p className="status success">{statusMessage}</p> : null}
          {errorMessage ? <p className="status error">{errorMessage}</p> : null}
          {vbaStatus ? (
            <div className="statusPanel">
              <span className="sectionTag">VBA Extraction</span>
              <h3>{vbaStatusLabel(vbaStatus)}</h3>
              <p>{vbaMessage}</p>
            </div>
          ) : null}
        </section>

        {analysisPlan ? (
          <section className="panel planPanel">
            <div className="panelHeader">
              <div>
                <p className="sectionTag">Generated Plan</p>
                <h2>Application Build Plan</h2>
              </div>
            </div>

            <div className="planGrid">
              <PlanCard
                title="Database Plan"
                subtitle="Entities inferred from workbook structure"
                emptyMessage="No database entities were generated."
                items={analysisPlan.entities}
                renderItem={(entity) => (
                  <article className="planItem" key={entity.name || entity.table_name}>
                    <h3>{entity.name || "Unnamed Entity"}</h3>
                    <p><strong>Table:</strong> {entity.table_name || "-"}</p>
                    <p><strong>Primary Key:</strong> {entity.primary_key || "-"}</p>
                    <p><strong>Fields:</strong> {formatList(entity.fields)}</p>
                  </article>
                )}
              />

              <PlanCard
                title="Backend Plan"
                subtitle="Suggested APIs and business logic"
                emptyMessage="No backend plan was generated."
                items={[...(analysisPlan.api_mapping || []), ...(analysisPlan.business_rules || [])]}
                renderContent={() => (
                  <>
                    <div className="planSection">
                      <h3>API Mapping</h3>
                      {analysisPlan.api_mapping?.length ? (
                        analysisPlan.api_mapping.map((api) => (
                          <article className="planItem" key={`${api.method}-${api.endpoint}`}>
                            <h4>{api.name || "Unnamed API"}</h4>
                            <p><strong>Endpoint:</strong> {[api.method, api.endpoint].filter(Boolean).join(" ") || "-"}</p>
                            <p><strong>Purpose:</strong> {api.purpose || "-"}</p>
                          </article>
                        ))
                      ) : (
                        <p className="emptyText">No API mapping was generated.</p>
                      )}
                    </div>

                    <div className="planSection">
                      <h3>Business Rules</h3>
                      {analysisPlan.business_rules?.length ? (
                        analysisPlan.business_rules.map((rule, index) => (
                          <article className="planItem" key={`${index}-${rule}`}>
                            <p>{rule}</p>
                          </article>
                        ))
                      ) : (
                        <p className="emptyText">No business rules were generated.</p>
                      )}
                    </div>

                    <div className="planSection">
                      <h3>Macro Logic</h3>
                      {analysisPlan.macros?.length ? (
                        analysisPlan.macros.map((macro) => (
                          <article className="planItem" key={macro.name}>
                            <h4>{macro.name || "Unnamed Macro"}</h4>
                            <p><strong>Purpose:</strong> {macro.purpose || "-"}</p>
                            <p><strong>Inputs:</strong> {formatList(macro.inputs)}</p>
                            <p><strong>Outputs:</strong> {formatList(macro.outputs)}</p>
                            <p><strong>Logic:</strong> {macro.logic || "-"}</p>
                          </article>
                        ))
                      ) : (
                        <p className="emptyText">No macro logic was generated.</p>
                      )}
                    </div>
                  </>
                )}
              />

              <PlanCard
                title="Frontend Plan"
                subtitle="Suggested screens and user flow"
                emptyMessage="No frontend plan was generated."
                items={[...(analysisPlan.frontend_modules || []), ...(analysisPlan.app_flow || [])]}
                renderContent={() => (
                  <>
                    <div className="planSection">
                      <h3>Frontend Modules</h3>
                      {analysisPlan.frontend_modules?.length ? (
                        analysisPlan.frontend_modules.map((module) => (
                          <article className="planItem" key={`${module.name}-${module.type}`}>
                            <h4>{module.name || "Unnamed Module"}</h4>
                            <p><strong>Type:</strong> {module.type || "-"}</p>
                            <p><strong>Purpose:</strong> {module.purpose || "-"}</p>
                          </article>
                        ))
                      ) : (
                        <p className="emptyText">No frontend modules were generated.</p>
                      )}
                    </div>

                    <div className="planSection">
                      <h3>Application Flow</h3>
                      {analysisPlan.app_flow?.length ? (
                        <ol className="flowList">
                          {analysisPlan.app_flow.map((step, index) => (
                            <li key={`${index}-${step}`}>{step}</li>
                          ))}
                        </ol>
                      ) : (
                        <p className="emptyText">No application flow was generated.</p>
                      )}
                    </div>
                  </>
                )}
              />
            </div>
          </section>
        ) : null}

        {generatedApplication ? (
          <section className="panel planPanel">
            <div className="panelHeader">
              <div>
                <p className="sectionTag">Agent 2 Output</p>
                <h2>Generated Full-Stack App Zip</h2>
              </div>
            </div>

            <div className="builderGrid">
              <PlanCard
                title="Solution Summary"
                subtitle={generatedApplication.solution_summary?.name || "Generated MVP"}
                emptyMessage="No summary was generated."
                items={generatedApplication.solution_summary?.architecture || []}
                renderContent={() => (
                  <>
                    <div className="planItem">
                      <p><strong>Description:</strong> {generatedApplication.solution_summary?.description || "-"}</p>
                    </div>
                    <div className="planSection">
                      <h3>Architecture</h3>
                      {generatedApplication.solution_summary?.architecture?.length ? (
                        <ol className="flowList">
                          {generatedApplication.solution_summary.architecture.map((item, index) => (
                            <li key={`${index}-${item}`}>{item}</li>
                          ))}
                        </ol>
                      ) : (
                        <p className="emptyText">No architecture summary was generated.</p>
                      )}
                    </div>
                  </>
                )}
              />

              <PlanCard
                title="Database Package"
                subtitle="SQLite summary"
                emptyMessage="No database package was generated."
                items={generatedApplication.database?.tables || []}
                renderContent={() => (
                  <>
                    <div className="planSection">
                      <h3>Tables</h3>
                      {generatedApplication.database?.tables?.length ? (
                        generatedApplication.database.tables.map((table, index) => (
                          <article className="planItem" key={`${index}-${table.name || table}`}>
                            <pre className="inlineJson">{JSON.stringify(table, null, 2)}</pre>
                          </article>
                        ))
                      ) : (
                        <p className="emptyText">No table definitions were generated.</p>
                      )}
                    </div>
                    <div className="planSection">
                      <h3>Schema Included In Zip</h3>
                      <p className="emptyText">
                        {generatedApplication.database?.schema_sql
                          ? "The generated schema.sql file is included in the downloadable zip."
                          : "No schema SQL was generated."}
                      </p>
                    </div>
                  </>
                )}
              />

              <PlanCard
                title="Download Package"
                subtitle={downloadPackage?.filename || "App package zip"}
                emptyMessage="No download package was generated."
                items={downloadPackage ? [downloadPackage] : []}
                renderContent={() => (
                  downloadPackage ? (
                    <div className="planSection">
                      <div className="planItem">
                        <p><strong>Filename:</strong> {downloadPackage.filename}</p>
                        <a
                          className="downloadButton"
                          href={`${API_BASE_URL}${downloadPackage.download_url}`}
                          download={downloadPackage.filename}
                          target="_blank"
                          rel="noreferrer"
                        >
                          Download Generated Zip
                        </a>
                      </div>
                    </div>
                  ) : (
                    <p className="emptyText">No download package was generated.</p>
                  )
                )}
              />

              <PlanCard
                title="Run Steps"
                subtitle="How to continue building the React app"
                emptyMessage="No run steps were generated."
                items={generatedApplication.run_steps || []}
                renderContent={() => (
                  generatedApplication.run_steps?.length ? (
                    <ol className="flowList">
                      {generatedApplication.run_steps.map((step, index) => (
                        <li key={`${index}-${step}`}>{step}</li>
                      ))}
                    </ol>
                  ) : (
                    <p className="emptyText">No run steps were generated.</p>
                  )
                )}
              />
            </div>
          </section>
        ) : null}
      </main>
    </div>
  );
}

function PlanCard({ title, subtitle, items, emptyMessage, renderItem, renderContent }) {
  return (
    <section className="planCard">
      <p className="sectionTag">{title}</p>
      <h3>{subtitle}</h3>
      {renderContent ? (
        renderContent()
      ) : items?.length ? (
        items.map(renderItem)
      ) : (
        <p className="emptyText">{emptyMessage}</p>
      )}
    </section>
  );
}

function formatList(values) {
  if (!Array.isArray(values) || values.length === 0) return "-";
  return values.join(", ");
}

function vbaStatusLabel(status) {
  if (status === "extracted") return "VBA code extracted";
  if (status === "not_found") return "No VBA detected";
  if (status === "skipped") return "VBA extraction skipped";
  return status;
}

function formatBytes(bytes) {
  if (!bytes) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const exponent = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  const value = bytes / 1024 ** exponent;
  return `${value.toFixed(value >= 10 || exponent === 0 ? 0 : 1)} ${units[exponent]}`;
}
