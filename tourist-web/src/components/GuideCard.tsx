import { Link } from "react-router-dom";
import type { Language, SearchResult } from "../types";
import VerifiedBadge from "./VerifiedBadge";

/** A guide in a list: name, where they work, the verified level, and what they are good at. */
export default function GuideCard({ guide, language }: { guide: SearchResult; language: Language }) {
  const initials = guide.name.split(" ").map((part) => part[0]).join("").slice(0, 2);
  return (
    <article className="card guide-card">
      <div className="guide-head">
        <span className="avatar" aria-hidden="true">{initials}</span>
        <div>
          <h3 className="guide-name">{guide.name}</h3>
          <p className="muted capitalize">{guide.job_description || guide.job} · {guide.town}</p>
        </div>
      </div>
      {guide.verified_level > 0 ? <VerifiedBadge language={language} level={guide.verified_level} source={guide.verification_source} /> : <span className="member-verification">◷ Learning · not yet verified</span>}
      {guide.strengths.length > 0 && (
        <ul className="chips" aria-label="Strengths">
          {guide.strengths.map((strength) => <li key={strength} className="chip">{strength}</li>)}
        </ul>
      )}
      <p className="status-note">
        {guide.strengths_status === "confirmed" ? "Strengths confirmed by travellers" : "Strengths self-described, not yet confirmed"}
      </p>
      <p className="guide-rating">{guide.review_count ? `★ ${guide.average_rating} / 5 · ${guide.review_count} reviews` : "No reviews yet"}</p>
      <Link className="btn btn-secondary btn-block" to={`/guides/${guide.worker_id}?language=${language}`}>
        View guide
      </Link>
    </article>
  );
}
