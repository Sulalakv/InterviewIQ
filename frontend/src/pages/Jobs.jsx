import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  getJobs,
  createJob,
  getJobMatches,
  matchResumeWithJob,
} from "../api/job";
import { getResumes } from "../api/resume";
import AppLayout from "../components/AppLayout";
import EmptyState from "../components/EmptyState";
import AiLoadingBanner from "../components/AiLoadingBanner";
import {
  extractApiError,
  formatDate,
  MAX_JOB_DESC_CHARS,
} from "../utils/formatters";
import {
  AlertCircleIcon,
  BriefcaseIcon,
  CheckCircleIcon,
  PlusIcon,
  TargetIcon,
} from "../components/Icons";

function Jobs() {
  const navigate = useNavigate();

  const [jobs, setJobs] = useState([]);
  const [resumes, setResumes] = useState([]);
  const [matchCounts, setMatchCounts] = useState({});

  const [title, setTitle] = useState("");
  const [company, setCompany] = useState("");
  const [description, setDescription] = useState("");
  const [selectedResume, setSelectedResume] = useState({});

  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [matchingJob, setMatchingJob] = useState(null);

  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const loadData = async () => {
    try {
      setLoading(true);
      setError("");

      const [jobsData, resumesData] = await Promise.all([
        getJobs(),
        getResumes(),
      ]);

      const safeJobs = Array.isArray(jobsData) ? jobsData : [];
      const safeResumes = Array.isArray(resumesData) ? resumesData : [];

      setJobs(safeJobs);
      setResumes(safeResumes);

      // Default select first resume if none chosen yet
      if (safeResumes.length > 0) {
        setSelectedResume((prev) => {
          const next = { ...prev };
          safeJobs.forEach((job) => {
            if (!next[job.id]) {
              next[job.id] = String(safeResumes[0].id);
            }
          });
          return next;
        });
      }

      // Fetch previous match counts per job (non-blocking)
      const countEntries = await Promise.all(
        safeJobs.map(async (job) => {
          try {
            const list = await getJobMatches(job.id);
            return [job.id, Array.isArray(list) ? list : []];
          } catch {
            return [job.id, []];
          }
        })
      );
      const map = {};
      countEntries.forEach(([id, list]) => {
        map[id] = list;
      });
      setMatchCounts(map);
    } catch (err) {
      setError(extractApiError(err, "Unable to load jobs."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;

    const init = async () => {
      try {
        const [jobsData, resumesData] = await Promise.all([
          getJobs(),
          getResumes(),
        ]);

        if (!active) return;

        const safeJobs = Array.isArray(jobsData) ? jobsData : [];
        const safeResumes = Array.isArray(resumesData) ? resumesData : [];

        setError("");
        setJobs(safeJobs);
        setResumes(safeResumes);

        if (safeResumes.length > 0) {
          setSelectedResume((prev) => {
            const next = { ...prev };
            safeJobs.forEach((job) => {
              if (!next[job.id]) {
                next[job.id] = String(safeResumes[0].id);
              }
            });
            return next;
          });
        }

        const countEntries = await Promise.all(
          safeJobs.map(async (job) => {
            try {
              const list = await getJobMatches(job.id);
              return [job.id, Array.isArray(list) ? list : []];
            } catch {
              return [job.id, []];
            }
          })
        );
        if (!active) return;
        const map = {};
        countEntries.forEach(([id, list]) => {
          map[id] = list;
        });
        setMatchCounts(map);
      } catch (err) {
        if (!active) return;
        setError(extractApiError(err, "Unable to load jobs."));
      } finally {
        if (active) setLoading(false);
      }
    };

    init();
    return () => {
      active = false;
    };
  }, []);

  const handleCreateJob = async (e) => {
    e.preventDefault();
    if (creating) return;

    const cleanTitle = title.trim();
    const cleanCompany = company.trim();
    const cleanDesc = description.trim();

    if (!cleanTitle || !cleanDesc) {
      setError("Job title and description are required.");
      return;
    }

    if (cleanDesc.length > MAX_JOB_DESC_CHARS) {
      setError(
        `Job description must not exceed ${MAX_JOB_DESC_CHARS.toLocaleString()} characters for evidence-based matching.`
      );
      return;
    }

    try {
      setCreating(true);
      setError("");
      setMessage("");

      const result = await createJob({
        title: cleanTitle,
        company: cleanCompany || null,
        description: cleanDesc,
      });

      setMessage(`Job "${result.title}" saved successfully.`);
      setTitle("");
      setCompany("");
      setDescription("");
      await loadData();
    } catch (err) {
      setError(extractApiError(err, "Unable to create job."));
    } finally {
      setCreating(false);
    }
  };

  const handleMatch = async (jobId) => {
    if (matchingJob !== null) return;

    const resumeId = selectedResume[jobId];
    if (!resumeId) {
      setError("Please select an uploaded resume before running job matching.");
      return;
    }

    try {
      setMatchingJob(jobId);
      setError("");
      setMessage("");

      const result = await matchResumeWithJob(jobId, Number(resumeId));
      navigate(`/job-matches/${result.match_id}`);
    } catch (err) {
      setError(extractApiError(err, "Unable to match resume with job."));
    } finally {
      setMatchingJob(null);
    }
  };

  const descOverLimit = description.length > MAX_JOB_DESC_CHARS;

  return (
    <AppLayout
      breadcrumbs={[{ label: "Job matching" }]}
      title="Jobs & job matching"
      subtitle="Add a target role and run evidence-based RAG matching against any of your uploaded resumes."
      actions={
        <Link to="/job-matches" className="btn btn-secondary">
          View match history
        </Link>
      }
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

      {matchingJob !== null && (
        <AiLoadingBanner
          title="Running evidence-based job match..."
          description="Extracting key job requirements, retrieving supporting resume evidence with embeddings, and assessing coverage locally. This may take a minute or two."
        />
      )}

      <div className="stack-lg">
        {/* Create Job Form */}
        <section className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Add a target job</h2>
              <p className="card-description">
                Paste the job description so InterviewIQ can quote exact
                requirements and compare them with your resume evidence.
              </p>
            </div>
          </div>

          <form onSubmit={handleCreateJob} className="stack-md">
            <div className="grid-2">
              <div className="field">
                <label htmlFor="job-title">Job title</label>
                <input
                  id="job-title"
                  className="input"
                  type="text"
                  placeholder="e.g. Python Backend Developer"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  required
                  disabled={creating}
                />
              </div>

              <div className="field">
                <label htmlFor="job-company">Company name (optional)</label>
                <input
                  id="job-company"
                  className="input"
                  type="text"
                  placeholder="e.g. Acme Corp"
                  value={company}
                  onChange={(e) => setCompany(e.target.value)}
                  disabled={creating}
                />
              </div>
            </div>

            <div className="field">
              <div className="field-label-row">
                <label htmlFor="job-description">Job description</label>
                <span
                  className={`field-counter ${descOverLimit ? "over" : ""}`}
                >
                  {description.length.toLocaleString()} /{" "}
                  {MAX_JOB_DESC_CHARS.toLocaleString()} chars
                </span>
              </div>
              <textarea
                id="job-description"
                className="textarea"
                rows={7}
                placeholder="Paste the job description here (required skills, preferred qualifications, responsibilities)..."
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                required
                disabled={creating}
              />
              {descOverLimit && (
                <span
                  className="field-hint"
                  style={{ color: "var(--iq-danger-ink)" }}
                >
                  Please shorten the job description to{" "}
                  {MAX_JOB_DESC_CHARS.toLocaleString()} characters or fewer to
                  match the backend analysis limit.
                </span>
              )}
            </div>

            <div>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={creating || descOverLimit}
              >
                {creating ? (
                  <>
                    <span className="spinner spinner-sm" aria-hidden="true" />
                    Saving job...
                  </>
                ) : (
                  <>
                    <PlusIcon size={16} />
                    Save job description
                  </>
                )}
              </button>
            </div>
          </form>
        </section>

        {/* Saved Jobs List */}
        <section className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Saved jobs</h2>
              <p className="card-description">
                Select an uploaded resume and run evidence-based matching
              </p>
            </div>
            <span className="badge badge-neutral tabular-nums">
              {jobs.length} job{jobs.length !== 1 ? "s" : ""}
            </span>
          </div>

          {resumes.length === 0 && !loading && (
            <div className="alert alert-warning">
              <AlertCircleIcon size={17} />
              <div className="alert-content">
                Upload at least one resume on{" "}
                <Link to="/resumes" style={{ fontWeight: 600 }}>
                  My resumes
                </Link>{" "}
                before running a job match.
              </div>
            </div>
          )}

          {loading ? (
            <div className="loading-state" style={{ padding: "36px 16px" }}>
              <div className="spinner" aria-hidden="true" />
              <span>Loading saved jobs...</span>
            </div>
          ) : jobs.length === 0 ? (
            <EmptyState
              icon={<BriefcaseIcon size={22} />}
              title="No saved jobs yet"
              description="Use the form above to add your first target job description."
            />
          ) : (
            <div className="stack-md">
              {jobs.map((job) => {
                const jobMatches = matchCounts[job.id] || [];
                const latestMatch = jobMatches[0];
                const isMatching = matchingJob === job.id;

                return (
                  <article className="criterion-card" key={job.id} style={{ background: "var(--iq-surface)", padding: 20 }}>
                    <div
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "flex-start",
                        gap: 14,
                        flexWrap: "wrap",
                      }}
                    >
                      <div>
                        <h3
                          style={{
                            fontSize: 16.5,
                            fontWeight: 700,
                            color: "var(--iq-ink)",
                          }}
                        >
                          {job.title}
                        </h3>
                        <div className="list-item-meta" style={{ marginTop: 4 }}>
                          <span>
                            {job.company || "Company not specified"}
                          </span>
                          <span>·</span>
                          <span>Saved {formatDate(job.created_at)}</span>
                          <span>·</span>
                          <span>Job #{job.id}</span>
                        </div>
                      </div>

                      <div className="row-wrap">
                        {latestMatch ? (
                          <Link
                            to={`/job-matches/${latestMatch.match_id}`}
                            className="badge badge-emerald"
                          >
                            Latest match: {latestMatch.match_score}% coverage
                          </Link>
                        ) : (
                          <span className="badge badge-neutral">Not matched yet</span>
                        )}
                      </div>
                    </div>

                    <div className="job-description-preview">
                      {job.description}
                    </div>

                    <div className="match-runner-bar">
                      <div className="field">
                        <label htmlFor={`resume-select-${job.id}`}>
                          Resume to match
                        </label>
                        <select
                          id={`resume-select-${job.id}`}
                          className="select"
                          value={selectedResume[job.id] || ""}
                          onChange={(e) =>
                            setSelectedResume((prev) => ({
                              ...prev,
                              [job.id]: e.target.value,
                            }))
                          }
                          disabled={matchingJob !== null || resumes.length === 0}
                        >
                          <option value="">Choose an uploaded resume</option>
                          {resumes.map((resume) => (
                            <option key={resume.id} value={resume.id}>
                              {resume.filename} (Resume #{resume.id})
                            </option>
                          ))}
                        </select>
                      </div>

                      <button
                        type="button"
                        className="btn btn-primary"
                        onClick={() => handleMatch(job.id)}
                        disabled={
                          matchingJob !== null ||
                          resumes.length === 0 ||
                          !selectedResume[job.id]
                        }
                      >
                        {isMatching ? (
                          <>
                            <span
                              className="spinner spinner-sm"
                              aria-hidden="true"
                            />
                            Matching...
                          </>
                        ) : (
                          <>
                            <TargetIcon size={16} />
                            Match resume
                          </>
                        )}
                      </button>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </section>
      </div>
    </AppLayout>
  );
}

export default Jobs;
