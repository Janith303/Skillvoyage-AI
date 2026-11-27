import { useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import { api, ApiError } from "../api";
import type { Route } from "../types";

type RouteCategory = "culture" | "nature" | "beach" | "wildlife";
type RouteFilter = "all" | RouteCategory;

interface RouteCardData extends Route {
  image: string;
  imageAlt: string;
  categoryLabel: string;
  categories: RouteCategory[];
  difficulty?: string;
  suggested: boolean;
}

const FILTERS: { id: RouteFilter; label: string }[] = [
  { id: "all", label: "All routes" },
  { id: "culture", label: "Culture" },
  { id: "nature", label: "Nature" },
  { id: "beach", label: "Beach" },
  { id: "wildlife", label: "Wildlife" },
];

const SUGGESTED_ROUTES: RouteCardData[] = [
  {
    id: "suggested-cultural-triangle",
    title: "Cultural Triangle Day Trip",
    days: 1,
    region: "Sigiriya · Dambulla",
    stops: ["Sigiriya Rock Fortress", "Dambulla Cave Temple"],
    best_for: ["Culture"],
    notes: "Ancient rock fortress, cave temples and rich history in one day.",
    verified: false,
    image: "/images/routes/sigiriya.jpg",
    imageAlt: "Sigiriya Rock Fortress rising above the green landscape",
    categoryLabel: "Culture",
    categories: ["culture"],
    difficulty: "Easy",
    suggested: true,
  },
  {
    id: "suggested-kandy-ella",
    title: "Kandy & Ella Hill Country",
    days: 2,
    region: "Kandy · Nuwara Eliya · Ella",
    stops: ["Kandy", "Nuwara Eliya", "Ella"],
    best_for: ["Nature"],
    notes: "Scenic train rides, tea estates and cool hill country views.",
    verified: false,
    image: "/images/ella.jpg",
    imageAlt: "A train crossing the Nine Arch Bridge in Ella",
    categoryLabel: "Nature",
    categories: ["nature"],
    difficulty: "Moderate",
    suggested: true,
  },
  {
    id: "suggested-southern-coast",
    title: "Southern Coast Escape",
    days: 3,
    region: "Unawatuna · Galle · Mirissa",
    stops: ["Unawatuna", "Galle", "Mirissa"],
    best_for: ["Beach"],
    notes: "Historic fort, golden beaches and whale watching.",
    verified: false,
    image: "/images/routes/southern-coast.jpg",
    imageAlt: "Palm-fringed beach on Sri Lanka's southern coast",
    categoryLabel: "Beach",
    categories: ["beach"],
    difficulty: "Easy",
    suggested: true,
  },
  {
    id: "suggested-yala-safari",
    title: "Yala Wildlife Safari",
    days: 1,
    region: "Yala National Park",
    stops: ["Yala National Park"],
    best_for: ["Wildlife"],
    notes: "Spot leopards, elephants and a variety of wildlife with a local guide.",
    verified: false,
    image: "/images/routes/yala-wildlife.jpg",
    imageAlt: "A leopard portrait used as illustrative wildlife-safari imagery",
    categoryLabel: "Wildlife",
    categories: ["wildlife"],
    difficulty: "Moderate",
    suggested: true,
  },
  {
    id: "suggested-horton-plains",
    title: "Horton Plains & Nuwara Eliya",
    days: 2,
    region: "Horton Plains · Nuwara Eliya",
    stops: ["Horton Plains", "World's End", "Nuwara Eliya"],
    best_for: ["Hiking"],
    notes: "Hike to World's End and enjoy the cool climate and tea country.",
    verified: false,
    image: "/images/routes/horton-plains.jpg",
    imageAlt: "Rolling green hills and tea country in Sri Lanka",
    categoryLabel: "Hiking",
    categories: ["nature"],
    difficulty: "Moderate",
    suggested: true,
  },
  {
    id: "suggested-galle-heritage",
    title: "Galle Heritage Walk",
    days: 1,
    region: "Galle Fort",
    stops: ["Galle Fort", "Galle Lighthouse"],
    best_for: ["History"],
    notes: "Explore the historic Dutch fort, charming streets and seaside views.",
    verified: false,
    image: "/images/galle.jpg",
    imageAlt: "Galle Lighthouse and the historic coastal fort",
    categoryLabel: "History",
    categories: ["culture"],
    difficulty: "Easy",
    suggested: true,
  },
];

const HIGHLIGHTS: {
  icon: IconName;
  title: string;
  description: (verifiedRoutesAvailable: boolean) => string;
}[] = [
  {
    icon: "pin",
    title: "Handpicked routes",
    description: (verified) => verified ? "Checked by local guides" : "Suggested Sri Lankan itineraries",
  },
  {
    icon: "shield",
    title: "Reliable & safe",
    description: (verified) => verified ? "Verified local routes" : "Ask the assistant for checked local knowledge",
  },
  {
    icon: "calendar",
    title: "Flexible durations",
    description: () => "From 1 day to multi-day",
  },
  {
    icon: "leaf",
    title: "Real local experiences",
    description: () => "Culture, nature, beaches and wildlife",
  },
];

type IconName =
  | "pin"
  | "shield"
  | "calendar"
  | "leaf"
  | "clock"
  | "difficulty"
  | "culture"
  | "nature"
  | "beach"
  | "wildlife"
  | "map"
  | "sparkle"
  | "arrow"
  | "check";

function Icon({ name }: { name: IconName }) {
  const paths: Record<IconName, ReactNode> = {
    pin: <><path d="M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0Z" /><circle cx="12" cy="10" r="2.5" /></>,
    shield: <><path d="M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11Z" /><path d="m9 12 2 2 4-4" /></>,
    calendar: <><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M16 3v4M8 3v4M3 10h18" /></>,
    leaf: <><path d="M20 4c-8 0-14 3-14 10a6 6 0 0 0 6 6c7 0 10-6 8-16Z" /><path d="M5 21c2-5 5-8 11-11" /></>,
    clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>,
    difficulty: <><path d="M4 19V9M10 19V5M16 19v-7M22 19H2" /></>,
    culture: <><path d="M3 21h18M5 21V9l7-5 7 5v12M9 21v-7h6v7M3 9h18" /></>,
    nature: <><path d="m3 20 7-13 4 7 3-5 4 11H3Z" /><path d="M10 20v-4h4v4" /></>,
    beach: <><path d="M3 18c2-2 4-2 6 0s4 2 6 0 4-2 6 0" /><path d="M5 12a7 7 0 0 1 14 0M12 5v7" /></>,
    wildlife: <><path d="M7 10c1 0 2-1 2-2S8 5 7 5 5 7 5 8s1 2 2 2Zm10 0c1 0 2-1 2-2s-1-3-2-3-2 2-2 3 1 2 2 2ZM4 15c1 0 2-1 2-2s-1-3-2-3-2 2-2 3 1 2 2 2Zm16 0c1 0 2-1 2-2s-1-3-2-3-2 2-2 3 1 2 2 2Z" /><path d="M12 13c-3 0-6 3-6 6 0 2 2 3 4 2l2-1 2 1c2 1 4 0 4-2 0-3-3-6-6-6Z" /></>,
    map: <><path d="m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3V6Z" /><path d="M9 3v15m6-12v15" /><path d="M12 7c-1.6 0-3 1.3-3 3 0 2.2 3 5 3 5s3-2.8 3-5c0-1.7-1.4-3-3-3Z" /></>,
    sparkle: <><path d="m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3Z" /><path d="m19 16 .8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8L19 16Z" /></>,
    arrow: <><path d="M5 12h14M13 6l6 6-6 6" /></>,
    check: <path d="m5 12 4 4L19 6" />,
  };

  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      {paths[name]}
    </svg>
  );
}

function categoriesForRoute(route: Route): RouteCategory[] {
  const text = [
    route.title,
    route.region,
    route.notes,
    ...route.stops,
    ...route.best_for,
  ].join(" ").toLowerCase();
  const categories: RouteCategory[] = [];

  if (/\b(culture|history|heritage|temple|historic)\b/.test(text)) categories.push("culture");
  if (/\b(nature|adventure|hiking|hike|tea|forest|hill|mountain|scenery)\b/.test(text)) categories.push("nature");
  if (/\b(beach|beaches|coast|coastal|whale|sea)\b/.test(text)) categories.push("beach");
  if (/\b(wildlife|safari|leopard|elephant|bird)\b/.test(text)) categories.push("wildlife");

  return categories;
}

function imageForRoute(route: Route): { image: string; imageAlt: string } {
  const text = `${route.title} ${route.region} ${route.best_for.join(" ")}`.toLowerCase();

  if (/sigiriya|dambulla|cultural triangle/.test(text)) {
    return { image: "/images/routes/sigiriya.jpg", imageAlt: "Sigiriya Rock Fortress and surrounding landscape" };
  }
  if (/yala|wildlife|safari/.test(text)) {
    return { image: "/images/routes/yala-wildlife.jpg", imageAlt: "A leopard, illustrative of a Sri Lankan wildlife route" };
  }
  if (/beach|coast|mirissa|unawatuna|whale/.test(text)) {
    return { image: "/images/routes/southern-coast.jpg", imageAlt: "A palm-fringed beach on Sri Lanka's southern coast" };
  }
  if (/galle|fort|heritage/.test(text)) {
    return { image: "/images/galle.jpg", imageAlt: "Galle Lighthouse and the historic coastal fort" };
  }
  if (/ella|train|kandy|hill/.test(text)) {
    return { image: "/images/ella.jpg", imageAlt: "A train crossing the Nine Arch Bridge in Ella" };
  }
  if (/horton|tea|nuwara|plains/.test(text)) {
    return { image: "/images/routes/horton-plains.jpg", imageAlt: "Rolling green hills and tea country in Sri Lanka" };
  }
  return { image: "/images/trust-guide-exact-hero-photo.png", imageAlt: "A temple among the green landscapes of Sri Lanka" };
}

function toRouteCard(route: Route): RouteCardData {
  const image = imageForRoute(route);
  return {
    ...route,
    ...image,
    categoryLabel: route.best_for[0]
      ? route.best_for[0].replace(/\b\w/g, (letter) => letter.toUpperCase())
      : "Local route",
    categories: categoriesForRoute(route),
    suggested: false,
  };
}

function RouteCard({
  route,
  onView,
}: {
  route: RouteCardData;
  onView: (route: RouteCardData) => void;
}) {
  return (
    <article className="routes-card">
      <div className="routes-card-image">
        <img src={route.image} alt={route.imageAlt} loading="lazy" />
        <span className="routes-duration"><Icon name="clock" /> {route.days} day{route.days === 1 ? "" : "s"}</span>
        <span className={`routes-trust ${route.verified ? "is-verified" : "is-suggested"}`}>
          <Icon name={route.verified ? "check" : "sparkle"} />
          {route.verified ? "Guide checked" : route.suggested ? "Suggested · not verified" : "Draft · not checked"}
        </span>
      </div>
      <div className="routes-card-body">
        <h3>{route.title}</h3>
        <p className="routes-location"><Icon name="pin" /> <span>{route.region}</span></p>
        <p className="routes-description">{route.notes}</p>
        <div className="routes-card-footer">
          <div className="routes-tags">
            {route.difficulty && <span><Icon name="difficulty" /> {route.difficulty}</span>}
            <span><Icon name={route.categories[0] ?? "nature"} /> {route.categoryLabel}</span>
          </div>
          <button type="button" className="routes-view-button" onClick={() => onView(route)}>
            View route <Icon name="arrow" />
          </button>
        </div>
      </div>
    </article>
  );
}

/** Published local-guide routes take precedence; suggestions are clearly marked when none are published. */
export default function Routes() {
  const [routes, setRoutes] = useState<Route[] | null>(null);
  const [etiquette, setEtiquette] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [activeFilter, setActiveFilter] = useState<RouteFilter>("all");
  const [selectedRoute, setSelectedRoute] = useState<RouteCardData | null>(null);
  const dialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    Promise.all([api.routes(), api.etiquette()])
      .then(([found, tips]) => { setRoutes(found); setEtiquette(tips); })
      .catch((reason: unknown) => setError(reason instanceof ApiError ? reason.message : "Routes couldn't load."));
  }, []);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (selectedRoute && !dialog.open) dialog.showModal();
    else if (!selectedRoute && dialog.open) dialog.close();
  }, [selectedRoute]);

  const routeCards = useMemo(() => {
    if (routes === null || error) return [];
    return routes.length > 0 ? routes.map(toRouteCard) : SUGGESTED_ROUTES;
  }, [routes, error]);
  const visibleRoutes = routeCards.filter((route) =>
    activeFilter === "all" || route.categories.includes(activeFilter),
  );
  const showingSuggestions = routes?.length === 0 && !error;
  const verifiedRoutesAvailable = Boolean(routes?.length && routes.every((route) => route.verified));

  function openAssistant() {
    setSelectedRoute(null);
    window.dispatchEvent(new Event("lanka-assistant-open"));
  }

  return (
    <div className="routes-page">
      <header className="routes-intro">
        <div className="routes-intro-copy">
          <h1>Experiences &amp; Routes</h1>
          <p>
            {verifiedRoutesAvailable
              ? "Curated day trips and multi-day routes, checked by local guides."
              : "Suggested day trips and multi-day routes to inspire your Sri Lankan journey."}
          </p>
        </div>
      </header>

      <section className="routes-highlights" aria-label="Travel highlights">
        {HIGHLIGHTS.map((highlight) => (
          <div className="routes-highlight" key={highlight.title}>
            <span className="routes-highlight-icon"><Icon name={highlight.icon} /></span>
            <span>
              <strong>{highlight.title}</strong>
              <small>{highlight.description(verifiedRoutesAvailable)}</small>
            </span>
          </div>
        ))}
      </section>

      <section className="routes-featured" aria-labelledby="featured-routes-title">
        <div className="routes-section-head">
          <h2 id="featured-routes-title">Featured routes</h2>
          <a href="#route-cards" onClick={() => setActiveFilter("all")}>
            See all routes <Icon name="arrow" />
          </a>
        </div>

        <div className="routes-filters" aria-label="Filter routes by category">
          {FILTERS.map((filter) => (
            <button
              type="button"
              key={filter.id}
              className={activeFilter === filter.id ? "is-active" : ""}
              aria-pressed={activeFilter === filter.id}
              onClick={() => setActiveFilter(filter.id)}
            >
              {filter.label}
            </button>
          ))}
        </div>

        {error && <p className="routes-error" role="alert">{error}</p>}
        {routes === null && !error && <p className="routes-loading" role="status">Loading routes…</p>}
        {showingSuggestions && (
          <p className="routes-suggestion-note">
            No checked routes are published yet. These suggested itineraries are for inspiration and have not been verified by local guides.
          </p>
        )}

        {visibleRoutes.length > 0 ? (
          <div className="routes-grid" id="route-cards">
            {visibleRoutes.map((route) => (
              <RouteCard key={route.id} route={route} onView={setSelectedRoute} />
            ))}
          </div>
        ) : routes !== null && !error ? (
          <p className="routes-no-matches">No routes match this category yet.</p>
        ) : null}
      </section>

      <section className="routes-custom-plan" aria-labelledby="custom-route-title">
        <span className="routes-map-icon"><Icon name="map" /></span>
        <div className="routes-custom-copy">
          <h2 id="custom-route-title">Plan a custom route</h2>
          <p>Tell our AI Travel Assistant your interests, number of days and travel style, and get a personalized route.</p>
        </div>
        <button type="button" className="routes-ai-button" onClick={openAssistant}>
          <Icon name="sparkle" /> Design my route with AI <Icon name="arrow" />
        </button>
      </section>

      {etiquette.length > 0 && (
        <section className="routes-etiquette" aria-labelledby="routes-etiquette-title">
          <div>
            <p className="routes-eyebrow">A little local knowledge</p>
            <h2 id="routes-etiquette-title">Before you go</h2>
          </div>
          <ul>
            {etiquette.map((tip) => <li key={tip}><Icon name="check" /> {tip}</li>)}
          </ul>
        </section>
      )}

      <dialog
        ref={dialogRef}
        className="routes-dialog"
        aria-labelledby="route-dialog-title"
        onCancel={() => setSelectedRoute(null)}
        onClose={() => setSelectedRoute(null)}
        onClick={(event) => {
          if (event.target === event.currentTarget) dialogRef.current?.close();
        }}
      >
        {selectedRoute && (
          <div className="routes-dialog-content">
            <button type="button" className="routes-dialog-close" onClick={() => dialogRef.current?.close()} aria-label="Close route details">×</button>
            <img className="routes-dialog-image" src={selectedRoute.image} alt={selectedRoute.imageAlt} />
            <div className="routes-dialog-copy">
              <p className="routes-eyebrow">
                {selectedRoute.verified ? "Checked by a local guide" : "Suggested itinerary · not verified"}
              </p>
              <h2 id="route-dialog-title">{selectedRoute.title}</h2>
              <p className="routes-dialog-meta"><Icon name="clock" /> {selectedRoute.days} day{selectedRoute.days === 1 ? "" : "s"} <span>·</span> <Icon name="pin" /> {selectedRoute.region}</p>
              <p>{selectedRoute.notes}</p>
              <h3>Stops along the way</h3>
              <ol>{selectedRoute.stops.map((stop) => <li key={stop}>{stop}</li>)}</ol>
              {selectedRoute.best_for.length > 0 && (
                <p className="routes-dialog-best-for">Great for: {selectedRoute.best_for.join(", ")}</p>
              )}
              <button type="button" className="routes-ai-button" onClick={openAssistant}>
                <Icon name="sparkle" /> Ask the Travel Assistant <Icon name="arrow" />
              </button>
            </div>
          </div>
        )}
      </dialog>
    </div>
  );
}
