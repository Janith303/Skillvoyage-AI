export interface GuideReview { id: number; rating: number; comment: string; created_on: string }

export default function GuideReviews({ reviews = [] }: { reviews?: GuideReview[] }) {
  const average = reviews.length ? (reviews.reduce((sum, review) => sum + review.rating, 0) / reviews.length).toFixed(1) : null;
  return <section className="card guide-reviews"><div className="section-head"><h2 className="section-title">Traveller reviews</h2>{average && <span className="review-average">★ {average} / 5 · {reviews.length} {reviews.length === 1 ? "review" : "reviews"}</span>}</div>
    {reviews.length === 0 ? <p className="muted">No reviews yet. Reviews appear after a completed trip.</p> : <div className="stack">{reviews.map(review => <article className="traveller-review" key={review.id}><div><span aria-label={`${review.rating} out of 5 stars`}>{"★".repeat(review.rating)}{"☆".repeat(5 - review.rating)}</span><time dateTime={review.created_on}>{review.created_on}</time></div><small>Completed trip</small><p>{review.comment || "The traveller left a rating without a comment."}</p></article>)}</div>}
  </section>;
}
