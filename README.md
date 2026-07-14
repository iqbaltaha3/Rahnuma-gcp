# RouteMind (Rahnuma) — A Route Planner You Can Actually Talk To

## What is this, in one sentence?

You type something like *"How do I get from Okhla to Gurugram? I want a peaceful drive"* — in plain, natural language — and RouteMind figures out where those places are, plans multiple genuinely different routes, checks the weather and terrain along the way, and explains it all back to you in plain English, on a live map.

```
  💬 "I want a peaceful drive from Okhla to Gurugram"
              │
              ▼
   🧠 Understands what you actually want (not just where)
              │
              ▼
   🗺️  Plans real, different route options
              │
              ▼
   🌦️  Checks weather + terrain along each one
              │
              ▼
   📖 Explains it in plain English on a map
```

---

## The first thing worth understanding: this isn't just Google Maps with a chatbot skin

A lot of "AI + maps" tools just take your text, extract an origin and destination, and hand it to a normal map API. RouteMind does something a bit more ambitious: it tries to understand your *intent* — not just the two dots on the map, but the *kind* of journey you want — because the ordinary route-planning services (OSRM, the routing engine this uses) genuinely have no concept of "peaceful" or "scenic." They only understand basic on/off switches like "avoid tolls" or "avoid highways." RouteMind bridges that gap by having an AI classify what you actually meant, and then translating that into something the mapping engine *can* understand.

```
   You say: "somewhere peaceful, I'm not in a rush"
                        │
                        ▼
        AI classifies this as: "scenic"
                        │
                        ▼
   Turned into: route through a park/green space/water body,
                deliberately NOT the fastest path
```

---

## Three different tools live inside RouteMind — and it picks the right one for you

You don't have to know which mode you want. A built-in "orchestrator" reads your message first and quietly decides where it should go:

```
   💬 Your message
        │
        ▼
   🧭 Orchestrator classifies it as one of:
        │
        ├── 🛣️  "route"    → full route planning (Tool 1)
        ├── 🔍  "explore"  → tell me about a place (Tool 2)
        └── 💬  "general"  → just answer the question directly
```

If classification is ever uncertain, there's a simple keyword-based fallback so the app doesn't get stuck — it always ends up somewhere sensible.

### Tool 1: Route Planning — the core feature

This is the "get me from A to B" experience, but built to guarantee you actually get **more than one real option** to compare, and to understand *why* each route looks the way it does.

### Tool 2: Place Explorer — "tell me about this place"

If you ask something like *"tell me about Hauz Khas Village"* instead of asking for directions, RouteMind switches modes entirely: it looks up the place, pulls its actual boundary shape (so it can be drawn on the map, not just a single pin), finds nearby points of interest, and — this is the detail worth knowing — pulls **current, live web context** about the place rather than a static encyclopedia summary. That means it can surface things like recent news or events near a place, not just "this neighborhood is known for its parks," which a plain Wikipedia summary would already tell you and which never changes.

---

## Why "at least two routes" is a promise, not an accident

Normal routing engines have an "alternatives" option, but it's best-effort — very often, it just hands back one single route and nothing else, especially for shorter or simpler trips. RouteMind treats "give the user something to actually compare" as a hard requirement, so if the routing engine would otherwise only return one path, the system automatically makes a second request that deliberately excludes motorways — guaranteeing a genuinely different route rather than two versions of the same road.

```
   Ask the routing engine for alternatives
              │
              ▼
   Got 2+ genuinely different routes? ──Yes──▶ Done
              │
              No
              ▼
   Force a second route by excluding motorways
              │
              ▼
   Now you have at least 2 real options to compare
```

Every returned route is tagged with the "strategy" that produced it (default, avoid-highways, scenic, etc.), and that label shows up both as a badge in the interface and as something the written narrative explicitly explains — so you're never looking at two routes without knowing *why* they differ.

---

## What "scenic" actually means under the hood

When your intent is classified as wanting a peaceful or scenic journey, RouteMind doesn't just relabel the fastest route as "scenic." It goes and finds a real nearby park, garden, or body of water using open map data, and re-routes your journey *through* that place as a deliberate waypoint — so a "scenic" route is a genuinely different physical path, not just a different description of the same one.

---

## What gets checked along the way (not just at the start and end)

A detail that a lot of route planners skip entirely: RouteMind doesn't just check the weather at your starting point and destination. It splits your route into segments and samples weather and elevation **periodically along the entire path** — so it can flag something like "rain expected partway through" or "there's a steep climb around the halfway point" — things that matter for a real journey but that a simple "it's sunny in City A and City B" check would completely miss.

```
  Start 🏁───────🌤️───────🌧️───────⛰️───────🏁 Destination
                (segment)  (segment) (segment)
        Each checkpoint: weather + elevation sampled independently
```

This is also where **terrain profile** comes from: total ascent, total descent, and any notably steep stretches — genuinely useful if you're comparing routes and want to know one of them is a flat, easy drive while the other climbs a hill halfway through.

---

## How points of interest and "quiet, green" character get measured

Along each route, RouteMind pulls in nearby points of interest (using OpenStreetMap's Overpass API — a free, community-maintained map database) and uses them to score how "green" or dense/busy a stretch of road feels — which is exactly the kind of signal that feeds into deciding whether a route genuinely deserves to be called scenic, rather than just guessing from the road type alone.

---

## The narrative: turning numbers into something readable

Once all the route data, weather, elevation, and points of interest are gathered, an AI writes a plain-English narrative explaining the trip — not a list of coordinates and numbers, but something closer to what a knowledgeable local friend would tell you: which route is faster, which is prettier, where you might hit rain, where the road climbs. This is also the same AI system used to parse your original natural-language query in the first place — one consistent "voice" behind both understanding your request and explaining the result.

---

## The pieces working together, and why they're kept separate

RouteMind is split into a backend that does all the real work, and a frontend that's purely a window into it:

```
   🎨 Frontend (Streamlit)                  ⚙️ Backend (FastAPI)
   ┌─────────────────────┐                 ┌───────────────────────────┐
   │ Chat box              │── HTTP only ──▶│ Orchestrator (classifies)   │
   │ Live map (Folium)      │◀───────────────│ Route planner                │
   │ Route/place cards        │             │ Place explorer                 │
   └─────────────────────┘                 │ Weather / elevation / POIs       │
                                            │ AI narrative + intent classifier   │
                                            └───────────────────────────┘
```

The frontend **never** talks directly to the mapping, weather, or AI services itself — only ever through the backend's own endpoints. This isn't just tidiness: it means the backend could be reused later by a completely different interface (a mobile app, a voice assistant, anything) without duplicating any of the actual routing logic.

Under the hood, the backend itself is built from small, single-purpose pieces — one file handles geocoding (turning a place name into coordinates), one handles weather, one handles elevation, one talks to the routing engine, one splits a route into segments, one scores points of interest, one merges everything with periodic sampling, and one writes the final narrative. Each piece does exactly one job and can be understood (and tested) completely on its own, rather than one giant tangled file trying to do everything at once.

---

## Everything this runs on is free (except the two AI pieces)

A genuinely nice property of this project: nearly the entire stack is built on free, open data sources — map geocoding, the routing engine itself, points of interest, weather, and elevation data all come from free public services. The only two pieces that need a paid API key are the language model that powers query understanding and narrative writing, and the live web search used specifically for Place Explorer's "what's happening here right now" context. Everything else — the actual mapping and routing — costs nothing to run.

---

## Why this feels different from typing an address into a normal maps app

The whole point of RouteMind is that you never have to think in the vocabulary a normal map app expects (exact addresses, toggle switches for "avoid highways"). You just describe what you actually want, in your own words — quick, peaceful, avoiding the highway, curious about a neighborhood — and the system does the work of translating that into real routing decisions, then explains the result back to you the same way it understood the request: in plain language, not raw data.
