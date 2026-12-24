import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  getResumes,
  getResumeDetail,
  uploadResume,
  analyzeResume,
} from "../api/resume";
import AppLayout from "../components/AppLayout";
import EmptyState from "../components/EmptyState";
import AiLoadingBanner from "../components/AiLoadingBanner";
import {
  extractApiError,
  formatEnumLabel,
  formatFileSize,
  getFileExtension,
  validateResumeFile,
} from "../utils/formatters";
import {
  AlertCircleIcon,
  BarChartIcon,
  CheckCircleIcon,
  FileTextIcon,
  UploadCloudIcon,
  XIcon,
} from "../components/Icons";

function Resumes() {
  const navigate = useNavigate();
  const fileInputRef = useRef(null);

  const [resumes, setResumes] = useState([]);
  const [selectedFile, setSelectedFile] = useState(null);
  const [dragging, setDragging] = useState(false);

  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [analyzingId, setAnalyzingId] = useState(null);

  const [previewResume, setPreviewResume] = useState(null);
  const [previewLoading, setPreviewLoading] = useState(false);

  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const loadResumes = async () => {
    try {
      setLoading(true);
      setError("");
      const data = await getResumes();
      setResumes(Array.isArray(data) ? data : []);
    } catch (err) {
      setError(extractApiError(err, "Unable to load resumes."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;

    getResumes()
      .then((data) => {
        if (!active) return;
        setError("");
        setResumes(Array.isArray(data) ? data : []);
      })
      .catch((err) => {
        if (!active) return;
        setError(extractApiError(err, "Unable to load resumes."));
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!previewResume) return;
    const onKey = (e) => {
      if (e.key === "Escape") setPreviewResume(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [previewResume]);

  const handleSelectFile = (file) => {
    setMessage("");
    if (!file) return;

    const validationError = validateResumeFile(file);
    if (validationError) {
      setSelectedFile(null);
      setError(validationError);
      return;
    }

    setError("");
    setSelectedFile(file);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer?.files?.[0];
    if (file) handleSelectFile(file);
  };

  const handleUpload = async (e) => {
    e.preventDefault();
    if (uploading) return;

    const validationError = validateResumeFile(selectedFile);
    if (validationError) {
      setError(validationError);
      return;
    }

    try {
      setUploading(true);
      setError("");
      setMessage("");

      const result = await uploadResume(selectedFile);

      setMessage(
        `"${result.filename}" uploaded and parsed successfully. You can now inspect its extracted details or run a resume analysis.`
      );
      setSelectedFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
      await loadResumes();
    } catch (err) {
      setError(extractApiError(err, "Unable to upload resume."));
    } finally {
      setUploading(false);
    }
  };

  const handleAnalyze = async (resumeId) => {
    if (analyzingId !== null) return;

    try {
      setAnalyzingId(resumeId);
      setError("");
      setMessage("");
      await analyzeResume(resumeId);
      navigate(`/resumes/${resumeId}/analysis`);
    } catch (err) {
      setError(extractApiError(err, "Unable to analyze resume."));
    } finally {
      setAnalyzingId(null);
    }
  };

  const handleInspect = async (resumeId) => {
    try {
      setPreviewLoading(true);
      setError("");
      const data = await getResumeDetail(resumeId);
      setPreviewResume(data);
    } catch (err) {
      setError(extractApiError(err, "Unable to load resume details."));
    } finally {
      setPreviewLoading(false);
    }
  };

  const parsedSections = previewResume?.parsed_data?.sections || {};
  const parsedSkills = previewResume?.parsed_data?.skills || [];
  const sectionEntries = Object.entries(parsedSections).filter(
    ([, lines]) => Array.isArray(lines) && lines.length > 0
  );

  return (
    <AppLayout
      breadcrumbs={[{ label: "My resumes" }]}
      title="My resumes"
      subtitle="Upload PDF or DOCX resumes (up to 10 MB), inspect extracted skills and sections, and run structured resume checks."
    >
      {message && (
        <div className="alert alert-success" role="status">
          <CheckCircleIcon size={17} />
          <div className="alert-content">{message}</div>
        </div>
      )}

      {error && (
        <div className="alert alert-error" role="alert">
          <AlertCircleIcon size={17} />
          <div className="alert-content">{error}</div>
        </div>
      )}

      {analyzingId !== null && (
        <AiLoadingBanner
          title="Analyzing resume..."
          description="Generating structured resume feedback and heuristic readiness estimates."
        />
      )}

      <div className="stack-lg">
        {/* Upload Card */}
        <section className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Upload a resume</h2>
              <p className="card-description">
                Text-based PDF or DOCX files only · Maximum file size 10 MB
              </p>
            </div>
          </div>

          <form onSubmit={handleUpload}>
            <div
              className={`dropzone ${dragging ? "dragging" : ""}`}
              onDragOver={(e) => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  fileInputRef.current?.click();
                }
              }}
              aria-label="Drop a PDF or DOCX resume file here or click to browse"
            >
              <div className="dropzone-icon">
                <UploadCloudIcon size={22} />
              </div>
              <div className="dropzone-title">
                Click to select a file or drag and drop it here
              </div>
              <div className="dropzone-sub">
                Supported formats: .pdf, .docx (up to 10 MB)
              </div>

              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                className="sr-only"
                onChange={(e) => handleSelectFile(e.target.files?.[0])}
                disabled={uploading}
              />
            </div>

            {selectedFile && (
              <div className="selected-file-bar">
                <div className="list-item-main">
                  <span
                    className={`file-badge ${
                      getFileExtension(selectedFile.name) === ".docx"
                        ? "file-badge-docx"
                        : "file-badge-pdf"
                    }`}
                  >
                    {getFileExtension(selectedFile.name) === ".docx"
                      ? "DOCX"
                      : "PDF"}
                  </span>
                  <div className="list-item-body">
                    <div className="list-item-title">{selectedFile.name}</div>
                    <div className="list-item-meta">
                      {formatFileSize(selectedFile.size)}
                    </div>
                  </div>
                </div>

                <div className="list-item-actions">
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    onClick={() => {
                      setSelectedFile(null);
                      if (fileInputRef.current) fileInputRef.current.value = "";
                    }}
                    disabled={uploading}
                  >
                    <XIcon size={15} />
                    Remove
                  </button>
                  <button
                    type="submit"
                    className="btn btn-primary btn-sm"
                    disabled={uploading}
                  >
                    {uploading ? (
                      <>
                        <span className="spinner spinner-sm" aria-hidden="true" />
                        Uploading...
                      </>
                    ) : (
                      <>
                        <UploadCloudIcon size={15} />
                        Upload resume
                      </>
                    )}
                  </button>
                </div>
              </div>
            )}
          </form>
        </section>

        {/* Resume List */}
        <section className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Uploaded resumes</h2>
              <p className="card-description">
                Inspect extracted structure, run analysis, or view your latest
                report
              </p>
            </div>
            <span className="badge badge-neutral tabular-nums">
              {resumes.length} resume{resumes.length !== 1 ? "s" : ""}
            </span>
          </div>

          {loading ? (
            <div className="loading-state" style={{ padding: "36px 16px" }}>
              <div className="spinner" aria-hidden="true" />
              <span>Loading resumes...</span>
            </div>
          ) : resumes.length === 0 ? (
            <EmptyState
              icon={<FileTextIcon size={22} />}
              title="No resumes uploaded yet"
              description="Upload your first PDF or DOCX resume above to extract skills and start job matching."
            />
          ) : (
            <div className="stack-sm">
              {resumes.map((resume) => {
                const ext = getFileExtension(resume.filename || "");
                const badgeCls =
                  ext === ".docx"
                    ? "file-badge-docx"
                    : ext === ".pdf"
                    ? "file-badge-pdf"
                    : "file-badge-other";
                const badgeLabel =
                  ext === ".docx" ? "DOCX" : ext === ".pdf" ? "PDF" : "DOC";

                return (
                  <div className="list-item list-item-white" key={resume.id}>
                    <div className="list-item-main">
                      <span className={`file-badge ${badgeCls}`}>
                        {badgeLabel}
                      </span>
                      <div className="list-item-body">
                        <div className="list-item-title">{resume.filename}</div>
                        <div className="list-item-meta">
                          <span>Resume #{resume.id}</span>
                        </div>
                      </div>
                    </div>

                    <div className="list-item-actions">
                      <button
                        type="button"
                        className="btn btn-ghost btn-sm"
                        onClick={() => handleInspect(resume.id)}
                        disabled={previewLoading}
                      >
                        Extracted data
                      </button>

                      <Link
                        to={`/resumes/${resume.id}/analysis`}
                        className="btn btn-secondary btn-sm"
                      >
                        View analysis
                      </Link>

                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={() => handleAnalyze(resume.id)}
                        disabled={analyzingId !== null}
                      >
                        {analyzingId === resume.id ? (
                          <>
                            <span
                              className="spinner spinner-sm"
                              aria-hidden="true"
                            />
                            Analyzing...
                          </>
                        ) : (
                          <>
                            <BarChartIcon size={14} />
                            Run analysis
                          </>
                        )}
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      </div>

      {/* Parsed Resume Preview Modal */}
      {previewResume && (
        <div
          className="modal-backdrop"
          onClick={() => setPreviewResume(null)}
          role="dialog"
          aria-modal="true"
          aria-labelledby="resume-preview-title"
        >
          <div className="modal-panel stack-md" onClick={(e) => e.stopPropagation()}>
            <div className="card-header" style={{ marginBottom: 0 }}>
              <div>
                <h2 className="card-title" id="resume-preview-title">
                  {previewResume.filename}
                </h2>
                <p className="card-description">
                  Structured information extracted during upload (Resume #
                  {previewResume.id})
                </p>
              </div>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={() => setPreviewResume(null)}
                aria-label="Close modal"
              >
                <XIcon size={18} />
              </button>
            </div>

            <div>
              <h3
                style={{
                  fontSize: 13.5,
                  fontWeight: 700,
                  marginBottom: 8,
                  color: "var(--iq-ink)",
                }}
              >
                Extracted professional skills ({parsedSkills.length})
              </h3>
              {parsedSkills.length > 0 ? (
                <div className="tag-list">
                  {parsedSkills.map((skill, idx) => (
                    <span className="skill-chip skill-chip-emerald" key={idx}>
                      {skill}
                    </span>
                  ))}
                </div>
              ) : (
                <p className="field-hint">
                  No skills were automatically extracted from a skills section.
                </p>
              )}
            </div>

            <div className="stack-sm">
              <h3
                style={{
                  fontSize: 13.5,
                  fontWeight: 700,
                  color: "var(--iq-ink)",
                }}
              >
                Parsed resume sections
              </h3>
              {sectionEntries.length > 0 ? (
                sectionEntries.map(([sectionKey, lines]) => (
                  <div className="criterion-card" key={sectionKey}>
                    <div className="criterion-header">
                      <span className="criterion-title">
                        {formatEnumLabel(sectionKey)}
                      </span>
                      <span className="badge badge-neutral">
                        {lines.length} line{lines.length !== 1 ? "s" : ""}
                      </span>
                    </div>
                    <ul className="clean-list" style={{ fontSize: 13 }}>
                      {lines.map((line, i) => (
                        <li key={i}>{line}</li>
                      ))}
                    </ul>
                  </div>
                ))
              ) : (
                <p className="field-hint">
                  No structured sections were parsed from this resume.
                </p>
              )}
            </div>

            <div className="row-wrap" style={{ justifyContent: "flex-end" }}>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setPreviewResume(null)}
              >
                Close
              </button>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => {
                  const id = previewResume.id;
                  setPreviewResume(null);
                  handleAnalyze(id);
                }}
                disabled={analyzingId !== null}
              >
                Run analysis
              </button>
            </div>
          </div>
        </div>
      )}
    </AppLayout>
  );
}

export default Resumes;
