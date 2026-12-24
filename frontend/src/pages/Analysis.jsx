import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  analyzeResume,
  getResumeAnalysis,
  getResumeDetail,
} from "../api/resume";
import AppLayout from "../components/AppLayout";
import ScoreRing from "../components/ScoreRing";
import EmptyState from "../components/EmptyState";
import {
  extractApiError,
  formatDateTime,
  formatEnumLabel,
} from "../utils/formatters";
import {
  AlertCircleIcon,
  ArrowLeftIcon,
  BriefcaseIcon,
  FileTextIcon,
  InfoIcon,
  RefreshIcon,
} from "../components/Icons";

function Analysis() {
  const { resumeId } = useParams();

  const [analysis, setAnalysis] = useState(null);
  const [resumeDetail, setResumeDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  const fetchAnalysis = useCallback(async () => {
    const detailPromise = getResumeDetail(resumeId).catch(() => null);
    const analysisPromise = getResumeAnalysis(resumeId).catch((err) => {
      if (err.response?.status === 404) {
        return { __notFound: true };
      }
      throw err;
    });
    const [detailData, analysisData] = await Promise.all([
      detailPromise,
      analysisPromise,
    ]);
    return { detailData, analysisData };
  }, [resumeId]);

  const applyResult = useCallback(({ detailData, analysisData }) => {
    setResumeDetail(detailData);
    if (analysisData?.__notFound) {
      setAnalysis(null);
      setNotFound(true);
    } else {
      setAnalysis(analysisData);
      setNotFound(false);
    }
  }, []);

  useEffect(() => {
    let active = true;

    fetchAnalysis()
      .then((res) => {
        if (!active) return;
        setError("");
        applyResult(res);
      })
      .catch((err) => {
        if (!active) return;
        setError(extractApiError(err, "Unable to load resume analysis."));
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [fetchAnalysis, applyResult]);

  const handleRunAnalysis = async () => {
    if (running) return;
    try {
      setRunning(true);
      setError("");
      await analyzeResume(resumeId);
      const res = await fetchAnalysis();
      applyResult(res);
    } catch (err) {
      setError(extractApiError(err, "Unable to run resume analysis."));
    } finally {
      setRunning(false);
    }
  };

  const data = analysis?.analysis || {};
  const skills = resumeDetail?.parsed_data?.skills || [];
  const sections = resumeDetail?.parsed_data?.sections || {};
  const sectionEntries = Object.entries(sections).filter(
    ([, lines]) => Array.isArray(lines) && lines.length > 0
  );

  return (
    <AppLayout
      breadcrumbs={[
        { label: "My resumes", to: "/resumes" },
        { label: resumeDetail?.filename || `Resume #${resumeId}` },
      ]}
      title={resumeDetail?.filename || `Resume #${resumeId} analysis`}
      subtitle={
        analysis?.created_at
          ? `Latest rule-based estimate generated ${formatDateTime(
              analysis.created_at
            )}`
          : "Structured resume review and extracted professional information"
      }
      actions={
        <>
          <Link to="/resumes" className="btn btn-secondary">
            <ArrowLeftIcon size={15} />
            Back to resumes
          </Link>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={handleRunAnalysis}
            disabled={running}
          >
            {running ? (
              <>
                <span className="spinner spinner-sm" aria-hidden="true" />
                Analyzing...
              </>
            ) : (
              <>
                <RefreshIcon size={15} />
                {analysis ? "Re-run analysis" : "Run analysis"}
              </>
            )}
          </button>
          <Link to="/jobs" className="btn btn-primary">
            <BriefcaseIcon size={15} />
            Match with a job
          </Link>
        </>
      }
    >
      {error && (
        <div className="alert alert-error" role="alert">
          <AlertCircleIcon size={17} />
          <div className="alert-content">{error}</div>
        </div>
      )}

      {loading ? (
        <div className="loading-state">
          <div className="spinner" aria-hidden="true" />
          <span>Loading resume analysis...</span>
        </div>
      ) : notFound && !analysis ? (
        <EmptyState
          icon={<FileTextIcon size={24} />}
          title="No analysis saved for this resume yet"
          description="Run a structured rule-based analysis to review section completeness, estimated readiness, strengths, and recommendations."
          actions={
            <button
              type="button"
              className="btn btn-primary"
              onClick={handleRunAnalysis}
              disabled={running}
            >
              {running ? "Analyzing..." : "Run resume analysis"}
            </button>
          }
        />
      ) : analysis ? (
        <div className="stack-lg">
          {/* Estimate Disclaimer */}
          <div className="alert alert-neutral" style={{ marginBottom: 0 }}>
            <InfoIcon size={17} />
            <div className="alert-content">
              <strong>Scores are heuristic estimates:</strong> Overall score and
              ATS readiness estimate are calculated by rule-based checks of
              section coverage, extracted skills, and measurable language. They
              do not represent an actual employer ATS result.
            </div>
          </div>

          {/* Score Rings */}
          <section className="grid-2">
            <div className="card">
              <div className="match-hero-summary" style={{ borderBottom: "none", paddingBottom: 0, marginBottom: 0 }}>
                <ScoreRing
                  value={analysis.overall_score}
                  size={112}
                  strokeWidth={10}
                  suffix=""
                  label="/ 100 est."
                />
                <div className="match-hero-copy">
                  <h3>Overall resume score (estimate)</h3>
                  <p>{data.resume_quality || "Rule-based structure and content review."}</p>
                </div>
              </div>
            </div>

            <div className="card">
              <div className="match-hero-summary" style={{ borderBottom: "none", paddingBottom: 0, marginBottom: 0 }}>
                <ScoreRing
                  value={analysis.ats_score}
                  size={112}
                  strokeWidth={10}
                  suffix=""
                  label="/ 100 est."
                />
                <div className="match-hero-copy">
                  <h3>ATS readiness estimate</h3>
                  <p>
                    Heuristic estimate of standard section presence (skills,
                    education, experience/projects, summary). Not an actual ATS
                    score.
                  </p>
                </div>
              </div>
            </div>
          </section>

          {/* Strengths & Areas to Improve */}
          <section className="grid-2">
            <div className="card">
              <h2 className="card-title" style={{ marginBottom: 12 }}>
                Strengths
              </h2>
              {data.strengths?.length > 0 ? (
                <ul className="clean-list">
                  {data.strengths.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              ) : (
                <p className="field-hint">No strengths recorded.</p>
              )}
            </div>

            <div className="card">
              <h2 className="card-title" style={{ marginBottom: 12 }}>
                Areas to improve
              </h2>
              {data.weaknesses?.length > 0 ? (
                <ul className="clean-list">
                  {data.weaknesses.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              ) : (
                <p className="field-hint">
                  No major structural gaps flagged by the heuristic check.
                </p>
              )}
            </div>
          </section>

          {/* Recommendations */}
          {data.recommendations?.length > 0 && (
            <section className="card">
              <h2 className="card-title" style={{ marginBottom: 12 }}>
                Recommendations
              </h2>
              <ul className="clean-list">
                {data.recommendations.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </section>
          )}

          {/* Extracted Professional Skills */}
          <section className="card">
            <div className="card-header" style={{ marginBottom: 12 }}>
              <div>
                <h2 className="card-title">Extracted professional skills</h2>
                <p className="card-description">
                  Skills identified from your resume&apos;s skills section
                </p>
              </div>
              <span className="badge badge-emerald tabular-nums">
                {skills.length} skill{skills.length !== 1 ? "s" : ""}
              </span>
            </div>

            {skills.length > 0 ? (
              <div className="tag-list" style={{ marginBottom: 14 }}>
                {skills.map((skill, idx) => (
                  <span className="skill-chip skill-chip-emerald" key={idx}>
                    {skill}
                  </span>
                ))}
              </div>
            ) : (
              <p className="field-hint" style={{ marginBottom: 10 }}>
                No dedicated skills list was extracted during parsing.
              </p>
            )}

            {Array.isArray(data.skill_analysis) &&
              data.skill_analysis.length > 0 && (
                <div className="stack-sm">
                  {data.skill_analysis.map((line, idx) => (
                    <p
                      key={idx}
                      style={{ fontSize: 13.5, color: "var(--iq-ink-secondary)" }}
                    >
                      {line}
                    </p>
                  ))}
                </div>
              )}
          </section>

          {/* Section Breakdown */}
          <section className="grid-3">
            <div className="card card-compact">
              <h3 className="card-title" style={{ fontSize: 15, marginBottom: 6 }}>
                Experience
              </h3>
              <p style={{ fontSize: 13.5, color: "var(--iq-ink-secondary)" }}>
                {data.experience_analysis || "No experience analysis available."}
              </p>
            </div>
            <div className="card card-compact">
              <h3 className="card-title" style={{ fontSize: 15, marginBottom: 6 }}>
                Projects
              </h3>
              <p style={{ fontSize: 13.5, color: "var(--iq-ink-secondary)" }}>
                {data.project_analysis || "No project analysis available."}
              </p>
            </div>
            <div className="card card-compact">
              <h3 className="card-title" style={{ fontSize: 15, marginBottom: 6 }}>
                Education
              </h3>
              <p style={{ fontSize: 13.5, color: "var(--iq-ink-secondary)" }}>
                {data.education_analysis || "No education analysis available."}
              </p>
            </div>
          </section>

          {/* Structured parsed content */}
          {sectionEntries.length > 0 && (
            <section className="card stack-md">
              <div>
                <h2 className="card-title">Structured resume content</h2>
                <p className="card-description">
                  Parsed sections used for evidence-based job matching
                </p>
              </div>
              <div className="grid-2">
                {sectionEntries.map(([key, lines]) => (
                  <div className="criterion-card" key={key}>
                    <div className="criterion-header">
                      <span className="criterion-title">
                        {formatEnumLabel(key)}
                      </span>
                      <span className="badge badge-neutral">
                        {lines.length}
                      </span>
                    </div>
                    <ul className="clean-list" style={{ fontSize: 13 }}>
                      {lines.map((line, i) => (
                        <li key={i}>{line}</li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            </section>
          )}
        </div>
      ) : null}
    </AppLayout>
  );
}

export default Analysis;
