import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../api/axios";
import { getJobs } from "../api/job";
import { getResumes } from "../api/resume";
import AppLayout from "../components/AppLayout";
import ScoreRing from "../components/ScoreRing";
import EmptyState from "../components/EmptyState";
import {
  extractApiError,
  formatDate,
  getRecentInterviewRefs,
} from "../utils/formatters";
import {
  AlertCircleIcon,
  ArrowRightIcon,
  BarChartIcon,
  BriefcaseIcon,
  FileTextIcon,
  PlayCircleIcon,
  RefreshIcon,
  TargetIcon,
  UploadCloudIcon,
} from "../components/Icons";

function Dashboard() {
  const [dashboard, setDashboard] = useState(null);
  const [jobLookup, setJobLookup] = useState({});
  const [resumeLookup, setResumeLookup] = useState({});
  const [currentUser, setCurrentUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDashboardPayload = useCallback(async () => {
    const [dashRes, jobsData, resumesData] = await Promise.all([
      api.get("/dashboard/"),
      getJobs().catch(() => []),
      getResumes().catch(() => []),
    ]);

    const jMap = {};
    (jobsData || []).forEach((j) => {
      jMap[j.id] = j;
    });

    const rMap = {};
    (resumesData || []).forEach((r) => {
      rMap[r.id] = r;
    });

    return { dashData: dashRes.data, jMap, rMap };
  }, []);

  const fetchDashboard = useCallback(async () => {
    try {
      setLoading(true);
      setError("");
      const { dashData, jMap, rMap } = await loadDashboardPayload();
      setDashboard(dashData);
      setJobLookup(jMap);
      setResumeLookup(rMap);
    } catch (err) {
      setError(
        extractApiError(err, "Unable to load dashboard. Please try again.")
      );
    } finally {
      setLoading(false);
    }
  }, [loadDashboardPayload]);

  useEffect(() => {
    let active = true;

    loadDashboardPayload()
      .then(({ dashData, jMap, rMap }) => {
        if (!active) return;
        setError("");
        setDashboard(dashData);
        setJobLookup(jMap);
        setResumeLookup(rMap);
      })
      .catch((err) => {
        if (!active) return;
        setError(
          extractApiError(err, "Unable to load dashboard. Please try again.")
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [loadDashboardPayload]);

  const counts = dashboard?.counts || {};
  const latestResume = dashboard?.latest_resume;
  const latestAnalysis = dashboard?.latest_analysis;
  const recentJobs = dashboard?.recent_jobs || [];
  const recentMatches = dashboard?.recent_matches || [];
  const recentResumes = dashboard?.recent_resumes || [];

  const localInterviewRefs = currentUser
    ? getRecentInterviewRefs(currentUser.id).slice(0, 3)
    : [];

  return (
    <AppLayout
      breadcrumbs={[{ label: "Overview" }]}
      title={
        currentUser?.name
          ? `Welcome back, ${currentUser.name.split(" ")[0]}`
          : "Workspace overview"
      }
      subtitle="Upload your resume, match against target jobs with evidence-based AI, practice mock interviews, and build a focused preparation roadmap."
      onUserLoaded={setCurrentUser}
      actions={
        <>
          <Link to="/resumes" className="btn btn-secondary">
            <UploadCloudIcon size={16} />
            Upload resume
          </Link>
          <Link to="/jobs" className="btn btn-primary">
            <BriefcaseIcon size={16} />
            Add target job
          </Link>
        </>
      }
    >
      {error && (
        <div className="alert alert-error" role="alert">
          <AlertCircleIcon size={17} />
          <div className="alert-content">{error}</div>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={fetchDashboard}
          >
            <RefreshIcon size={14} />
            Retry
          </button>
        </div>
      )}

      {loading ? (
        <div className="loading-state">
          <div className="spinner" aria-hidden="true" />
          <span>Loading your workspace...</span>
        </div>
      ) : dashboard ? (
        <div className="stack-lg">
          {/* KPIs from actual /dashboard/ counts */}
          <section className="grid-4" aria-label="Workspace statistics">
            <Link to="/resumes" className="stat-card">
              <div>
                <div className="stat-label">Uploaded resumes</div>
                <div className="stat-value">{counts.resumes ?? 0}</div>
              </div>
              <span className="stat-icon-box">
                <FileTextIcon size={18} />
              </span>
            </Link>

            <Link to="/jobs" className="stat-card">
              <div>
                <div className="stat-label">Saved jobs</div>
                <div className="stat-value">{counts.jobs ?? 0}</div>
              </div>
              <span className="stat-icon-box">
                <BriefcaseIcon size={18} />
              </span>
            </Link>

            <Link to="/resumes" className="stat-card">
              <div>
                <div className="stat-label">Resume analyses</div>
                <div className="stat-value">{counts.analyses ?? 0}</div>
              </div>
              <span className="stat-icon-box">
                <BarChartIcon size={18} />
              </span>
            </Link>

            <Link to="/job-matches" className="stat-card">
              <div>
                <div className="stat-label">Job matches</div>
                <div className="stat-value">{counts.matches ?? 0}</div>
              </div>
              <span className="stat-icon-box">
                <TargetIcon size={18} />
              </span>
            </Link>
          </section>

          {/* Quick Actions */}
          <section className="grid-3" aria-label="Quick actions">
            <Link to="/resumes" className="action-tile">
              <span className="stat-icon-box">
                <UploadCloudIcon size={18} />
              </span>
              <div>
                <div className="action-tile-title">Upload &amp; analyze resume</div>
                <div className="action-tile-desc">
                  Add a PDF or DOCX (max 10 MB) and inspect extracted skills.
                </div>
              </div>
            </Link>

            <Link to="/jobs" className="action-tile">
              <span className="stat-icon-box">
                <BriefcaseIcon size={18} />
              </span>
              <div>
                <div className="action-tile-title">Run job matching</div>
                <div className="action-tile-desc">
                  Compare a resume against a role using evidence-based RAG.
                </div>
              </div>
            </Link>

            <Link to="/interviews" className="action-tile">
              <span className="stat-icon-box">
                <PlayCircleIcon size={18} />
              </span>
              <div>
                <div className="action-tile-title">Start interview preparation</div>
                <div className="action-tile-desc">
                  Practice personalized questions from any completed job match.
                </div>
              </div>
            </Link>
          </section>

          {/* Latest Resume & Analysis */}
          {latestAnalysis ? (
            <section className="card">
              <div className="card-header">
                <div>
                  <h2 className="card-title">Latest resume analysis</h2>
                  <p className="card-description">
                    {latestResume?.filename ||
                      resumeLookup[latestAnalysis.resume_id]?.filename ||
                      `Resume #${latestAnalysis.resume_id}`}{" "}
                    · Rule-based estimate (heuristic scoring, not an actual ATS
                    result)
                  </p>
                </div>
                <Link
                  to={`/resumes/${latestAnalysis.resume_id}/analysis`}
                  className="btn btn-secondary btn-sm"
                >
                  View full report
                  <ArrowRightIcon size={14} />
                </Link>
              </div>

              <div className="grid-2" style={{ alignItems: "center" }}>
                <div className="row-wrap" style={{ gap: 24 }}>
                  <ScoreRing
                    value={latestAnalysis.overall_score}
                    size={106}
                    strokeWidth={9}
                    suffix=""
                    label="Overall est."
                  />
                  <ScoreRing
                    value={latestAnalysis.ats_score}
                    size={106}
                    strokeWidth={9}
                    suffix=""
                    label="ATS est."
                  />
                </div>

                <div className="stack-sm">
                  {latestAnalysis.analysis?.strengths?.length > 0 && (
                    <div>
                      <div
                        style={{
                          fontSize: 12.5,
                          fontWeight: 600,
                          color: "var(--iq-ink-muted)",
                          marginBottom: 6,
                        }}
                      >
                        Key strengths
                      </div>
                      <ul className="clean-list">
                        {latestAnalysis.analysis.strengths
                          .slice(0, 3)
                          .map((s, idx) => (
                            <li key={idx}>{s}</li>
                          ))}
                      </ul>
                    </div>
                  )}

                  {latestAnalysis.analysis?.recommendations?.length > 0 && (
                    <div style={{ marginTop: 6 }}>
                      <div
                        style={{
                          fontSize: 12.5,
                          fontWeight: 600,
                          color: "var(--iq-ink-muted)",
                          marginBottom: 6,
                        }}
                      >
                        Top recommendation
                      </div>
                      <p
                        style={{
                          fontSize: 13.5,
                          color: "var(--iq-ink-secondary)",
                        }}
                      >
                        {latestAnalysis.analysis.recommendations[0]}
                      </p>
                    </div>
                  )}
                </div>
              </div>
            </section>
          ) : latestResume ? (
            <section className="card">
              <div className="list-item list-item-white" style={{ border: "none", padding: 0 }}>
                <div className="list-item-main">
                  <span className="stat-icon-box">
                    <FileTextIcon size={18} />
                  </span>
                  <div className="list-item-body">
                    <div className="list-item-title">{latestResume.filename}</div>
                    <div className="list-item-meta">
                      <span>Resume #{latestResume.id}</span>
                      <span>·</span>
                      <span>Not analyzed yet</span>
                    </div>
                  </div>
                </div>
                <div className="list-item-actions">
                  <Link to="/resumes" className="btn btn-primary btn-sm">
                    Analyze resume
                  </Link>
                </div>
              </div>
            </section>
          ) : null}

          {/* Two-column Recent Activity */}
          <section className="grid-2">
            {/* Recent Job Matches */}
            <div className="card">
              <div className="card-header">
                <div>
                  <h2 className="card-title">Recent job matches</h2>
                  <p className="card-description">
                    Requirement coverage across your latest matches
                  </p>
                </div>
                <Link to="/job-matches" className="btn btn-ghost btn-sm">
                  View all
                </Link>
              </div>

              {recentMatches.length === 0 ? (
                <EmptyState
                  icon={<TargetIcon size={22} />}
                  title="No job matches yet"
                  description="Match one of your uploaded resumes against a saved job description."
                  actions={
                    <Link to="/jobs" className="btn btn-primary btn-sm">
                      Go to job matching
                    </Link>
                  }
                />
              ) : (
                <div className="stack-sm">
                  {recentMatches.slice(0, 4).map((match) => {
                    const job = jobLookup[match.job_id];
                    const resume = resumeLookup[match.resume_id];
                    return (
                      <div className="list-item" key={match.match_id}>
                        <div className="list-item-body">
                          <div className="list-item-title">
                            {job?.title || `Job #${match.job_id}`}
                          </div>
                          <div className="list-item-meta">
                            {job?.company && <span>{job.company}</span>}
                            <span>
                              {resume?.filename || `Resume #${match.resume_id}`}
                            </span>
                            <span>{formatDate(match.created_at)}</span>
                          </div>
                        </div>

                        <div className="list-item-actions">
                          {typeof match.match_score === "number" && (
                            <span className="badge badge-emerald tabular-nums">
                              {match.match_score}% coverage
                            </span>
                          )}
                          <Link
                            to={`/job-matches/${match.match_id}`}
                            className="btn btn-secondary btn-sm"
                          >
                            Open
                          </Link>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {/* Recent Jobs */}
            <div className="card">
              <div className="card-header">
                <div>
                  <h2 className="card-title">Saved jobs</h2>
                  <p className="card-description">
                    Recently added target roles
                  </p>
                </div>
                <Link to="/jobs" className="btn btn-ghost btn-sm">
                  Manage jobs
                </Link>
              </div>

              {recentJobs.length === 0 ? (
                <EmptyState
                  icon={<BriefcaseIcon size={22} />}
                  title="No jobs saved yet"
                  description="Paste a target job description to start evidence-based matching."
                  actions={
                    <Link to="/jobs" className="btn btn-primary btn-sm">
                      Add your first job
                    </Link>
                  }
                />
              ) : (
                <div className="stack-sm">
                  {recentJobs.slice(0, 4).map((job) => (
                    <div className="list-item" key={job.id}>
                      <div className="list-item-body">
                        <div className="list-item-title">{job.title}</div>
                        <div className="list-item-meta">
                          <span>{job.company || "Company not specified"}</span>
                          <span>·</span>
                          <span>{formatDate(job.created_at)}</span>
                        </div>
                      </div>
                      <Link to="/jobs" className="btn btn-secondary btn-sm">
                        Match
                      </Link>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </section>

          {/* Recent Resumes & Browser-Known Interview Activity */}
          {(recentResumes.length > 0 || localInterviewRefs.length > 0) && (
            <section className="grid-2">
              <div className="card">
                <div className="card-header">
                  <div>
                    <h2 className="card-title">Recent resumes</h2>
                    <p className="card-description">
                      Your uploaded documents ready for analysis or matching
                    </p>
                  </div>
                  <Link to="/resumes" className="btn btn-ghost btn-sm">
                    View all
                  </Link>
                </div>

                {recentResumes.length === 0 ? (
                  <p className="field-hint">No resumes uploaded yet.</p>
                ) : (
                  <div className="stack-sm">
                    {recentResumes.slice(0, 4).map((resume) => {
                      const isDocx = /\.docx$/i.test(resume.filename || "");
                      return (
                        <div className="list-item" key={resume.id}>
                          <div className="list-item-main">
                            <span
                              className={`file-badge ${
                                isDocx ? "file-badge-docx" : "file-badge-pdf"
                              }`}
                            >
                              {isDocx ? "DOCX" : "PDF"}
                            </span>
                            <div className="list-item-body">
                              <div className="list-item-title">
                                {resume.filename}
                              </div>
                              <div className="list-item-meta">
                                Resume #{resume.id}
                              </div>
                            </div>
                          </div>
                          <Link
                            to={`/resumes/${resume.id}/analysis`}
                            className="btn btn-secondary btn-sm"
                          >
                            Analysis
                          </Link>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>

              <div className="card">
                <div className="card-header">
                  <div>
                    <h2 className="card-title">Interview practice</h2>
                    <p className="card-description">
                      Recently accessed sessions in this browser
                    </p>
                  </div>
                  <Link to="/interviews" className="btn btn-ghost btn-sm">
                    Open hub
                  </Link>
                </div>

                {localInterviewRefs.length === 0 ? (
                  <EmptyState
                    icon={<PlayCircleIcon size={22} />}
                    title="No recent sessions in this browser"
                    description="Start a mock interview from any job match, or load an existing session by ID."
                    actions={
                      <Link to="/interviews" className="btn btn-primary btn-sm">
                        Go to mock interviews
                      </Link>
                    }
                  />
                ) : (
                  <div className="stack-sm">
                    {localInterviewRefs.map((ref) => (
                      <div className="list-item" key={ref.interview_id}>
                        <div className="list-item-body">
                          <div className="list-item-title">
                            {ref.job_title ||
                              `Interview session #${ref.interview_id}`}
                          </div>
                          <div className="list-item-meta">
                            <span>Session #{ref.interview_id}</span>
                            {ref.match_id && <span>Match #{ref.match_id}</span>}
                            {typeof ref.answered_count === "number" &&
                              typeof ref.total_questions === "number" && (
                                <span>
                                  {ref.answered_count}/{ref.total_questions}{" "}
                                  answered
                                </span>
                              )}
                          </div>
                        </div>
                        <Link
                          to={`/interviews/${ref.interview_id}`}
                          className="btn btn-secondary btn-sm"
                        >
                          Resume
                        </Link>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </section>
          )}
        </div>
      ) : null}
    </AppLayout>
  );
}

export default Dashboard;
