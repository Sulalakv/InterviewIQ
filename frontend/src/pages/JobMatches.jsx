import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getJobs, getJobMatches } from "../api/job";
import { getResumes } from "../api/resume";
import AppLayout from "../components/AppLayout";
import EmptyState from "../components/EmptyState";
import { extractApiError, formatDate } from "../utils/formatters";
import {
  AlertCircleIcon,
  ArrowRightIcon,
  BriefcaseIcon,
  HistoryIcon,
  PlayCircleIcon,
  RouteIcon,
} from "../components/Icons";

function JobMatches() {
  const [matches, setMatches] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;

    const loadMatches = async () => {
      try {
        const [jobsData, resumesData] = await Promise.all([
          getJobs(),
          getResumes().catch(() => []),
        ]);

        const jobs = Array.isArray(jobsData) ? jobsData : [];
        const resumeMap = {};
        (Array.isArray(resumesData) ? resumesData : []).forEach((r) => {
          resumeMap[r.id] = r.filename;
        });

        const matchGroups = await Promise.all(
          jobs.map(async (job) => {
            const list = await getJobMatches(job.id);
            return (Array.isArray(list) ? list : []).map((match) => ({
              ...match,
              jobTitle: job.title,
              company: job.company,
              resumeFilename:
                resumeMap[match.resume_id] || `Resume #${match.resume_id}`,
            }));
          })
        );

        const allMatches = matchGroups
          .flat()
          .sort((a, b) => new Date(b.created_at) - new Date(a.created_at));

        if (!active) return;
        setError("");
        setMatches(allMatches);
      } catch (err) {
        if (!active) return;
        setError(extractApiError(err, "Unable to load job match history."));
      } finally {
        if (active) setLoading(false);
      }
    };

    loadMatches();
    return () => {
      active = false;
    };
  }, []);

  return (
    <AppLayout
      breadcrumbs={[{ label: "History" }]}
      title="Job match history"
      subtitle="Review previous evidence-based job matching reports, start mock interviews, or build a preparation roadmap."
      actions={
        <Link to="/jobs" className="btn btn-primary">
          <BriefcaseIcon size={15} />
          New job match
        </Link>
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
          <span>Loading job match history...</span>
        </div>
      ) : matches.length === 0 ? (
        <EmptyState
          icon={<HistoryIcon size={24} />}
          title="No job matches recorded yet"
          description="Save a target job description and match it against one of your uploaded resumes to view results here."
          actions={
            <Link to="/jobs" className="btn btn-primary">
              Go to job matching
            </Link>
          }
        />
      ) : (
        <div className="stack-md">
          {matches.map((match) => {
            const assessments = match.analysis?.requirement_assessments || [];
            const isRag = assessments.length > 0;
            const matchedCount = assessments.filter(
              (a) => a.status === "matched"
            ).length;
            const partialCount = assessments.filter(
              (a) => a.status === "partial"
            ).length;
            const unconfirmedCount = assessments.filter(
              (a) => a.status === "unconfirmed"
            ).length;

            return (
              <div className="card card-compact" key={match.match_id}>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "flex-start",
                    gap: 16,
                    flexWrap: "wrap",
                  }}
                >
                  <div style={{ minWidth: 0, flex: 1 }}>
                    <div className="row-wrap" style={{ marginBottom: 4 }}>
                      <h2
                        style={{
                          fontSize: 16.5,
                          fontWeight: 700,
                          color: "var(--iq-ink)",
                        }}
                      >
                        {match.jobTitle}
                      </h2>
                      {isRag ? (
                        <span className="badge badge-emerald">Evidence-based</span>
                      ) : (
                        <span className="badge badge-neutral">Legacy match</span>
                      )}
                    </div>

                    <div className="list-item-meta">
                      <span>{match.company || "Company not specified"}</span>
                      <span>·</span>
                      <span>{match.resumeFilename}</span>
                      <span>·</span>
                      <span>{formatDate(match.created_at)}</span>
                      <span>·</span>
                      <span>Match #{match.match_id}</span>
                    </div>

                    {isRag && (
                      <div className="row-wrap" style={{ marginTop: 10 }}>
                        <span className="badge badge-success">
                          {matchedCount} matched
                        </span>
                        <span className="badge badge-info">
                          {partialCount} partial
                        </span>
                        <span className="badge badge-warning">
                          {unconfirmedCount} unconfirmed
                        </span>
                      </div>
                    )}
                  </div>

                  <div
                    style={{
                      display: "flex",
                      flexDirection: "column",
                      alignItems: "flex-end",
                      gap: 10,
                    }}
                  >
                    <div style={{ textAlign: "right" }}>
                      <span
                        className="tabular-nums"
                        style={{
                          fontSize: 28,
                          fontWeight: 700,
                          color: "var(--iq-primary)",
                          lineHeight: 1,
                        }}
                      >
                        {match.match_score ?? "—"}%
                      </span>
                      <span
                        style={{
                          display: "block",
                          fontSize: 11.5,
                          color: "var(--iq-ink-muted)",
                        }}
                      >
                        requirement coverage
                      </span>
                    </div>

                    <div className="row-wrap">
                      {isRag && (
                        <>
                          <Link
                            to={`/interviews?matchId=${match.match_id}`}
                            className="btn btn-ghost btn-sm"
                          >
                            <PlayCircleIcon size={14} />
                            Interview
                          </Link>
                          <Link
                            to={`/roadmap?matchId=${match.match_id}`}
                            className="btn btn-ghost btn-sm"
                          >
                            <RouteIcon size={14} />
                            Roadmap
                          </Link>
                        </>
                      )}
                      <Link
                        to={`/job-matches/${match.match_id}`}
                        className="btn btn-primary btn-sm"
                      >
                        View report
                        <ArrowRightIcon size={14} />
                      </Link>
                    </div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </AppLayout>
  );
}

export default JobMatches;
